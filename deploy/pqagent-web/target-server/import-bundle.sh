#!/usr/bin/env bash
set -euo pipefail
umask 077

die() {
  printf 'pqagent-import: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Usage: import-bundle.sh --bundle DIR [options]

Verify a target-server bundle, check Docker storage, restore the pruned runtime
and data to standard target paths, validate Node 24, Landlock, 12 skills, and
model.json, then load and identify the image. It never starts a container or
changes nginx, DNS, frp, or another service.

Options:
  --bundle DIR      protected transfer bundle (required)
  --verify-only     verify hashes and bundle metadata without changing files or Docker
  --force           replace non-empty destinations, keeping timestamped backups
  --skip-docker     test only: skip Docker checks and image loading
  --skip-probe      test only: skip landlock-run --probe
  --target-root DIR rehearsal only: restore below DIR, skip ownership and container checks
  -h, --help        show this help

Run without --target-root as root (or sudo). Existing non-empty destinations
are refused unless --force is explicit. Forced replacements are renamed beside
their destination as NAME.preimport-<UTC timestamp>, never deleted. An existing
crypto-harness-web container is refused even with --force because importing
writes bind-mounted directories while Docker may be using them.
EOF
}

require_value() {
  [[ $# -ge 2 && -n "$2" ]] || die "$1 requires a value"
}

for command_name in awk basename chmod cp cut date df dirname find gzip grep id mkdir mktemp mv realpath rmdir sed sha256sum sort tar uname wc; do
  command -v "$command_name" >/dev/null 2>&1 || die "required command is unavailable: $command_name"
done

validate_relative_path() {
  local path="$1"
  [[ -n "$path" && "$path" != /* && "$path" != *$'\n'* && "$path" != *$'\\'* ]] ||
    die "bundle metadata contains an invalid relative path"
  while [[ "$path" == ./* ]]; do path="${path#./}"; done
  case "/$path/" in
    */../*|*/./*) die "bundle metadata contains a parent or current-directory path component" ;;
  esac
  printf '%s' "$path"
}

validate_archive_names() {
  local archive="$1"
  local role="$2"
  local name
  while IFS= read -r name; do
    name="${name#./}"
    [[ -n "$name" ]] || continue
    [[ "$name" != /* && "$name" != *$'\n'* && "$name" != *$'\\'* ]] ||
      die "$role archive contains an unsafe absolute or control-character path"
    case "/$name/" in
      */../*) die "$role archive contains a parent-directory path" ;;
    esac
  done < <(tar -tf "$archive")
}

require_role_directory() {
  local target="$1"
  local label="$2"
  if [[ -e "$target" || -L "$target" ]]; then
    [[ ! -L "$target" && -d "$target" ]] ||
      die "$label destination exists and is not a plain directory: $target"
    if [[ -n "$(find "$target" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
      [[ "$FORCE" == true ]] ||
        die "$label destination is not empty: $target (pass --force to keep a backup and replace it)"
    fi
  fi
}

BUNDLE=""
VERIFY_ONLY=false
FORCE=false
SKIP_DOCKER=false
SKIP_PROBE=false
TARGET_ROOT=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --bundle) require_value "$@"; BUNDLE="$2"; shift 2 ;;
    --verify-only) VERIFY_ONLY=true; shift ;;
    --force) FORCE=true; shift ;;
    --skip-docker) SKIP_DOCKER=true; shift ;;
    --skip-probe) SKIP_PROBE=true; shift ;;
    --target-root) require_value "$@"; TARGET_ROOT="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown option '$1'; run --help" ;;
  esac
done

[[ -n "$BUNDLE" ]] || die "--bundle is required; run --help"
[[ -d "$BUNDLE" && ! -L "$BUNDLE" ]] || die "bundle is not a plain directory: $BUNDLE"
BUNDLE="$(realpath -e -- "$BUNDLE")"
[[ -f "$BUNDLE/MANIFEST.sha256" && ! -L "$BUNDLE/MANIFEST.sha256" ]] ||
  die "bundle MANIFEST.sha256 is missing"

declare -A MANIFEST_FILES=()
declare -A MANIFEST_DIGESTS=()
manifest_count=0
while IFS= read -r line || [[ -n "$line" ]]; do
  [[ "$line" =~ ^([0-9a-f]{64})\ \ ([^[:space:]].*)$ ]] ||
    die "MANIFEST.sha256 contains a malformed row"
  digest="${BASH_REMATCH[1]}"
  member="$(validate_relative_path "${BASH_REMATCH[2]}")"
  [[ "$member" != MANIFEST.sha256 ]] || die "MANIFEST.sha256 must not list itself"
  [[ -z "${MANIFEST_FILES[$member]+x}" ]] || die "MANIFEST.sha256 repeats $member"
  MANIFEST_FILES["$member"]=1
  MANIFEST_DIGESTS["$member"]="$digest"
  manifest_count=$((manifest_count + 1))
done < "$BUNDLE/MANIFEST.sha256"

actual_count=0
while IFS= read -r -d '' member; do
  member="$(validate_relative_path "$member")"
  [[ -n "${MANIFEST_FILES[$member]+x}" ]] || die "bundle file is not covered by MANIFEST.sha256: $member"
  actual_count=$((actual_count + 1))
done < <(cd -- "$BUNDLE" && find . ! -type d ! -path './MANIFEST.sha256' -printf '%P\0')
[[ "$actual_count" -eq "$manifest_count" ]] ||
  die "MANIFEST.sha256 does not list every bundle file"
printf 'pqagent-import: verifying bundle SHA-256 manifest\n' >&2
(
  cd -- "$BUNDLE"
  sha256sum -c --strict MANIFEST.sha256 >/dev/null
) || die "bundle checksum verification failed"

[[ -f "$BUNDLE/metadata/format.tsv" && ! -L "$BUNDLE/metadata/format.tsv" ]] ||
  die "bundle format metadata is missing"
IFS=$'\t' read -r format_key format_value format_extra < "$BUNDLE/metadata/format.tsv" || true
[[ "$format_key" == format && "$format_value" == pqagent-target-bundle-v1 && -z "${format_extra:-}" ]] ||
  die "unsupported bundle format"

declare -A ROLE_INDEX=()
declare -a ROLE_NAMES=() ROLE_TARGETS=() ROLE_ARCHIVES=()
while IFS=$'\t' read -r role kind target archive extra; do
  if [[ -z "${role:-}" || "$role" == role ]]; then
    continue
  fi
  [[ -z "${extra:-}" && -n "$kind" && -n "$target" && -n "$archive" ]] ||
    die "layout metadata contains a malformed row"
  case "$role" in image|runtime|config|state|workspace) ;; *) die "unknown layout role: $role" ;; esac
  [[ -z "${ROLE_INDEX[$role]+x}" ]] || die "layout metadata repeats role $role"
  archive="$(validate_relative_path "$archive")"
  [[ -f "$BUNDLE/$archive" && ! -L "$BUNDLE/$archive" ]] ||
    die "layout archive is missing or not a regular file: $archive"
  ROLE_INDEX["$role"]="${#ROLE_NAMES[@]}"
  ROLE_NAMES+=("$role")
  ROLE_TARGETS+=("$target")
  ROLE_ARCHIVES+=("$archive")
done < "$BUNDLE/metadata/layout.tsv"

expected_targets=(
  "runtime:/opt/crypto-harness:roles/runtime.tar"
  "config:/srv/pqagent/config:roles/config.tar"
  "state:/srv/pqagent/state:roles/state.tar"
  "workspace:/srv/pqagent/workspace:roles/workspace.tar"
)
for expected in "${expected_targets[@]}"; do
  IFS=: read -r role target archive <<<"$expected"
  [[ -v "ROLE_INDEX[$role]" ]] || die "bundle is missing the $role role"
  index="${ROLE_INDEX[$role]}"
  [[ "${ROLE_TARGETS[$index]}" == "$target" && "${ROLE_ARCHIVES[$index]}" == "$archive" ]] ||
    die "bundle role $role does not use the supported target layout"
done
[[ -v "ROLE_INDEX[image]" ]] || die "bundle is missing the image role"
image_index="${ROLE_INDEX[image]}"
[[ "${ROLE_TARGETS[$image_index]}" == docker:* && "${ROLE_ARCHIVES[$image_index]}" == image/* ]] ||
  die "bundle image role has an unsupported layout"
[[ "${#ROLE_NAMES[@]}" -eq 5 ]] || die "bundle contains an unexpected extra role"

IMAGE_NAME="" IMAGE_ID="" IMAGE_MANIFEST_ID="" IMAGE_PLATFORM="" IMAGE_ARCHIVE="" IMAGE_SHA256=""
while IFS=$'\t' read -r key value extra; do
  [[ -z "${extra:-}" && -n "$key" && -n "$value" ]] || die "image metadata contains a malformed row"
  case "$key" in
    name) [[ -z "$IMAGE_NAME" ]] || die "image metadata repeats name"; IMAGE_NAME="$value" ;;
    id) [[ -z "$IMAGE_ID" ]] || die "image metadata repeats id"; IMAGE_ID="$value" ;;
    manifest_id) [[ -z "$IMAGE_MANIFEST_ID" ]] || die "image metadata repeats manifest_id"; IMAGE_MANIFEST_ID="$value" ;;
    platform) [[ -z "$IMAGE_PLATFORM" ]] || die "image metadata repeats platform"; IMAGE_PLATFORM="$value" ;;
    archive) [[ -z "$IMAGE_ARCHIVE" ]] || die "image metadata repeats archive"; IMAGE_ARCHIVE="$value" ;;
    sha256) [[ -z "$IMAGE_SHA256" ]] || die "image metadata repeats sha256"; IMAGE_SHA256="$value" ;;
    *) die "image metadata contains unknown field $key" ;;
  esac
done < "$BUNDLE/metadata/image.tsv"

[[ -n "$IMAGE_NAME" && "$IMAGE_NAME" != *$'\n'* ]] || die "image metadata has no valid name"
[[ "$IMAGE_ID" =~ ^sha256:[0-9a-f]{64}$ ]] || die "image metadata has an invalid image ID"
[[ -z "$IMAGE_MANIFEST_ID" || "$IMAGE_MANIFEST_ID" =~ ^sha256:[0-9a-f]{64}$ ]] ||
  die "image metadata has an invalid manifest ID"
[[ "$IMAGE_PLATFORM" == linux/amd64 ]] || die "image metadata must describe linux/amd64"
[[ "$IMAGE_ARCHIVE" == "${ROLE_ARCHIVES[$image_index]}" ]] ||
  die "image metadata and layout name different archives"
[[ "$IMAGE_SHA256" =~ ^[0-9a-f]{64}$ ]] || die "image metadata has an invalid archive digest"
[[ "$IMAGE_SHA256" == "${MANIFEST_DIGESTS[$IMAGE_ARCHIVE]:-}" ]] ||
  die "image archive digest does not match image metadata"

printf 'pqagent-import: manifest, layout, and image metadata verified\n' >&2
if [[ "$VERIFY_ONLY" == true ]]; then
  printf 'pqagent-import: verify-only PASS; no files, images, or services were changed\n'
  exit 0
fi

[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] ||
  die "target must run Linux on x86_64"

REAL_TARGET=true
RUNTIME_TARGET="/opt/crypto-harness"
CONFIG_TARGET="/srv/pqagent/config"
STATE_TARGET="/srv/pqagent/state"
WORKSPACE_TARGET="/srv/pqagent/workspace"
if [[ -n "$TARGET_ROOT" ]]; then
  REAL_TARGET=false
  TARGET_ROOT="$(realpath -m -- "$TARGET_ROOT")"
  [[ "$TARGET_ROOT" != / ]] || die "refusing to use / as --target-root"
  RUNTIME_TARGET="$TARGET_ROOT/opt/crypto-harness"
  CONFIG_TARGET="$TARGET_ROOT/srv/pqagent/config"
  STATE_TARGET="$TARGET_ROOT/srv/pqagent/state"
  WORKSPACE_TARGET="$TARGET_ROOT/srv/pqagent/workspace"
else
  [[ "$(id -u)" -eq 0 ]] || die "run as root or with sudo (or use --target-root for a disposable rehearsal)"
fi

if [[ "$SKIP_DOCKER" == false ]]; then
  command -v docker >/dev/null 2>&1 || die "Docker is required to check storage and load the image"
  docker_version="$(docker version --format '{{.Server.Version}}' 2>/dev/null)" ||
    die "Docker daemon is unavailable"
  docker_major="${docker_version%%.*}"
  [[ "$docker_major" =~ ^[0-9]+$ && "$docker_major" -ge 24 ]] ||
    die "Docker 24 or newer is required, found $docker_version"
  docker_root="$(docker info --format '{{.DockerRootDir}}' 2>/dev/null)" ||
    die "cannot read Docker data-root from the daemon"
  [[ "$docker_root" == /* && "$docker_root" != *$'\n'* ]] ||
    die "Docker daemon returned an invalid data-root: $docker_root"
  available_kib="$(df -Pk -- "$docker_root" | awk 'NR == 2 {print $4}')"
  [[ "$available_kib" =~ ^[0-9]+$ ]] || die "cannot determine free space for Docker data-root $docker_root"
  minimum_kib=$((25 * 1024 * 1024))
  if (( available_kib < minimum_kib )); then
    available_gib="$(awk -v k="$available_kib" 'BEGIN { printf "%.1f", k / 1048576 }')"
    die "Docker data-root $docker_root has ${available_gib} GiB available; at least 25 GiB is required. Free space or resize/migrate the Docker filesystem with host approval; import will not resize storage or change DockerRootDir"
  fi
  if "$REAL_TARGET" && docker container inspect crypto-harness-web >/dev/null 2>&1; then
    die "container crypto-harness-web already exists; remove it explicitly before replacing bind-mounted runtime/data"
  fi
fi

require_role_directory "$RUNTIME_TARGET" runtime
require_role_directory "$CONFIG_TARGET" config
require_role_directory "$STATE_TARGET" state
require_role_directory "$WORKSPACE_TARGET" workspace

declare -A STAGE_PATHS=()
cleanup_stages() {
  local stage
  for stage in "${STAGE_PATHS[@]}"; do
    if [[ -n "$stage" && -d "$stage" ]]; then rm -rf -- "$stage"; fi
  done
}
trap cleanup_stages EXIT

prepare_stage() {
  local role="$1"
  local destination="$2"
  local archive="$3"
  local parent
  parent="$(dirname -- "$destination")"
  mkdir -p -- "$parent"
  STAGE_PATHS["$role"]="$(mktemp -d "$parent/.$(basename -- "$destination").import.XXXXXX")"
  validate_archive_names "$BUNDLE/$archive" "$role"
  tar --no-same-owner --no-same-permissions --no-wildcards -C "${STAGE_PATHS[$role]}" -xf "$BUNDLE/$archive"
}

for role in runtime config state workspace; do
  index="${ROLE_INDEX[$role]}"
  case "$role" in
    runtime) destination="$RUNTIME_TARGET" ;;
    config) destination="$CONFIG_TARGET" ;;
    state) destination="$STATE_TARGET" ;;
    workspace) destination="$WORKSPACE_TARGET" ;;
  esac
  printf 'pqagent-import: preparing %s\n' "$role" >&2
  prepare_stage "$role" "$destination" "${ROLE_ARCHIVES[$index]}"
done

RUNTIME_STAGE="${STAGE_PATHS[runtime]}"
CONFIG_STAGE="${STAGE_PATHS[config]}"
STATE_STAGE="${STAGE_PATHS[state]}"
WORKSPACE_STAGE="${STAGE_PATHS[workspace]}"

for required in \
  apps/cli/lib/bin.js \
  packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml \
  packages/cryptanalysis/skill-cryptanalysis/assets/symmetric-cryptography-security-skill/SKILL.md \
  bin/node \
  deploy/pqagent-web/entrypoint.mjs \
  deploy/pqagent-web/verify.mjs \
  deploy/pqagent-web/prompt.txt \
  native/system/packages/linux-x64/bin/landlock-run; do
  [[ -e "$RUNTIME_STAGE/$required" ]] || die "runtime archive is missing $required"
done
[[ -x "$RUNTIME_STAGE/bin/node" ]] || die "packaged Node executable is not executable"
node_version="$("$RUNTIME_STAGE/bin/node" --version 2>/dev/null)" || die "packaged Node executable cannot run on this host"
[[ "$node_version" == v24.* ]] || die "packaged Node must be v24, found $node_version"
[[ -x "$RUNTIME_STAGE/native/system/packages/linux-x64/bin/landlock-run" ]] ||
  die "packaged landlock-run is not executable"

skill_root="$RUNTIME_STAGE/packages/cryptanalysis/skill-cryptanalysis/assets"
skill_count="$(find "$skill_root" -mindepth 1 -maxdepth 1 -type d | wc -l)"
[[ "$skill_count" -eq 12 ]] || die "runtime must contain 12 PQAgent skills, found $skill_count"
while IFS= read -r -d '' skill_dir; do
  [[ -f "$skill_dir/SKILL.md" ]] || die "skill $(basename -- "$skill_dir") is missing SKILL.md"
done < <(find "$skill_root" -mindepth 1 -maxdepth 1 -type d -print0)

[[ -f "$CONFIG_STAGE/model.json" ]] || die "config archive is missing model.json"
if [[ -e "$CONFIG_STAGE/api-key" || -L "$CONFIG_STAGE/api-key" ]]; then
  [[ -f "$CONFIG_STAGE/api-key" && ! -L "$CONFIG_STAGE/api-key" ]] ||
    die "config api-key must be a regular file"
fi
[[ -d "$STATE_STAGE" ]] || die "state archive did not produce a directory"
[[ -d "$WORKSPACE_STAGE/input" && -d "$WORKSPACE_STAGE/results" ]] ||
  die "workspace archive must contain input/ and results/"

if [[ "$SKIP_PROBE" == false ]]; then
  printf 'pqagent-import: probing packaged landlock-run\n' >&2
  probe="$RUNTIME_STAGE/native/system/packages/linux-x64/bin/landlock-run"
  probe_status=0
  "$probe" --probe >/dev/null 2>&1 || probe_status=$?
  [[ "$probe_status" -eq 0 ]] ||
    die "Landlock probe failed with exit $probe_status; the target kernel must support Landlock"
fi

backup_stamp="$(date -u +%Y%m%dT%H%M%SZ)"
declare -a BACKUPS=()
commit_stage() {
  local role="$1"
  local source="$2"
  local destination="$3"
  if [[ -e "$destination" ]]; then
    rmdir -- "$destination" 2>/dev/null || {
      local backup="${destination}.preimport-${backup_stamp}"
      local counter=1
      while [[ -e "$backup" || -L "$backup" ]]; do
        backup="${destination}.preimport-${backup_stamp}-$(printf '%03d' "$counter")"
        counter=$((counter + 1))
      done
      mv -- "$destination" "$backup"
      BACKUPS+=("$backup")
      printf 'pqagent-import: kept previous %s at %s\n' "$role" "$backup" >&2
    }
  fi
  mv -- "$source" "$destination"
  STAGE_PATHS["$role"]=""
}

commit_stage runtime "$RUNTIME_STAGE" "$RUNTIME_TARGET"
commit_stage config "$CONFIG_STAGE" "$CONFIG_TARGET"
commit_stage state "$STATE_STAGE" "$STATE_TARGET"
commit_stage workspace "$WORKSPACE_STAGE" "$WORKSPACE_TARGET"
trap - EXIT

chmod 0700 -- "$CONFIG_TARGET" "$STATE_TARGET" "$WORKSPACE_TARGET" "$WORKSPACE_TARGET/input" "$WORKSPACE_TARGET/results"
find "$CONFIG_TARGET" -type f -exec chmod 0600 {} +
chmod -R go-rwx,u+rwX -- "$STATE_TARGET" "$WORKSPACE_TARGET/input" "$WORKSPACE_TARGET/results"
chmod -R u+rwX,go+rX,go-w -- "$RUNTIME_TARGET"
if [[ "$REAL_TARGET" == true ]]; then
  chown -R 0:0 -- "$RUNTIME_TARGET"
  chown -R 1000:1000 -- "$CONFIG_TARGET" "$STATE_TARGET" "$WORKSPACE_TARGET"
fi

if [[ "$SKIP_DOCKER" == false ]]; then
  printf 'pqagent-import: loading %s (compressed archive is fully decompressed)\n' "$IMAGE_NAME" >&2
  if ! gzip -dc -- "$BUNDLE/$IMAGE_ARCHIVE" | docker load >/dev/null; then
    die "Docker could not load the image archive"
  fi
  actual_id="$(docker image inspect --format '{{.Id}}' "$IMAGE_NAME" 2>/dev/null)" ||
    die "loaded image '$IMAGE_NAME' cannot be inspected"
  actual_platform="$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$IMAGE_NAME" 2>/dev/null)" ||
    die "loaded image '$IMAGE_NAME' has no readable platform"
  [[ "$actual_id" == "$IMAGE_ID" ]] ||
    die "loaded image ID $actual_id does not match bundle metadata $IMAGE_ID"
  [[ "$actual_platform" == "$IMAGE_PLATFORM" ]] ||
    die "loaded platform $actual_platform does not match $IMAGE_PLATFORM"
fi

printf 'pqagent-import: PASS: runtime, config, state, workspace, Node 24, Landlock, and 12 skills validated\n'
if [[ "$REAL_TARGET" == true ]]; then
  printf 'pqagent-import: no container was started and no nginx/frp/DNS setting was changed\n'
  printf 'pqagent-import: next: /opt/crypto-harness/deploy/pqagent-web/target-server/start.sh\n'
  printf 'pqagent-import: then: /opt/crypto-harness/deploy/pqagent-web/target-server/status.sh\n'
  printf 'pqagent-import: then: /opt/crypto-harness/deploy/pqagent-web/target-server/verify.sh\n'
else
  printf 'pqagent-import: rehearsal restored below %s and skipped ownership checks\n' "$TARGET_ROOT"
fi
