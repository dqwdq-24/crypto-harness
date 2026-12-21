#!/usr/bin/env bash
set -euo pipefail

die() {
  printf 'pqagent-import: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Usage: migrate-import.sh --bundle DIR [options]

Verify a migration bundle, restore its files without changing network
configuration, load and check the Docker image, and run the Landlock probe.
The script never starts the application, frpc, nginx, or a container.

Options:
  --bundle PATH      export bundle directory
  --target-root DIR  restore below DIR instead of the recorded absolute paths;
                     use this only for a disposable rehearsal or test
  --verify-only      verify the manifest and bundle metadata without restoring
                     files, loading the image, or probing Landlock
  --skip-restore     do not restore files
  --skip-docker      do not load or inspect the Docker image (test only)
  --skip-probe       do not run landlock-run --probe (test only)
  -h, --help         show this help

Without --target-root, paths are restored exactly as recorded in the bundle
because the launcher bind-mounts those paths. Existing non-empty destinations
are refused. The printed application commands are informational; this script
does not run them.
EOF
}

require_value() {
  [[ $# -ge 2 && -n "$2" ]] || die "$1 requires a value"
}

require_commands() {
  local command_name
  for command_name in awk basename chmod dirname find gzip mkdir realpath sha256sum tar uname; do
    command -v "$command_name" >/dev/null 2>&1 || die "required command is unavailable: $command_name"
  done
}

validate_relative_member() {
  local value="$1"
  [[ -n "$value" && "$value" != /* && "$value" != *$'\n'* && "$value" != *\\* ]] ||
    die "bundle contains an invalid relative path"
  case "/$value/" in
    */../*|*/./*) die "bundle contains a parent or current-directory path component" ;;
  esac
}

require_role_index() {
  local role="$1"
  [[ -v "ROLE_INDEX[$role]" ]] || die "bundle is missing the required '$role' entry"
}

BUNDLE=""
TARGET_ROOT=""
VERIFY_ONLY=false
SKIP_RESTORE=false
SKIP_DOCKER=false
SKIP_PROBE=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --bundle)
      require_value "$@"
      BUNDLE="$2"
      shift 2
      ;;
    --target-root)
      require_value "$@"
      TARGET_ROOT="$2"
      shift 2
      ;;
    --verify-only)
      VERIFY_ONLY=true
      shift
      ;;
    --skip-restore)
      SKIP_RESTORE=true
      shift
      ;;
    --skip-docker)
      SKIP_DOCKER=true
      shift
      ;;
    --skip-probe)
      SKIP_PROBE=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "unknown option '$1'; run --help"
      ;;
  esac
done

[[ -n "$BUNDLE" ]] || die "--bundle is required; run --help"
[[ -d "$BUNDLE" && ! -L "$BUNDLE" ]] || die "bundle must be a directory, not a symbolic link: $BUNDLE"
BUNDLE="$(realpath -e -- "$BUNDLE")"
require_commands

[[ -f "$BUNDLE/MANIFEST.sha256" && -f "$BUNDLE/metadata/layout.tsv" && -f "$BUNDLE/metadata/image.tsv" ]] ||
  die "bundle is missing its manifest or metadata files"

declare -A MANIFEST_FILES=()
MANIFEST_COUNT=0
while IFS= read -r line || [[ -n "$line" ]]; do
  [[ "$line" =~ ^[0-9a-f]{64}\ \ ([^[:space:]].*)$ ]] || die "manifest contains a malformed line"
  member="${BASH_REMATCH[1]}"
  while [[ "$member" == ./* ]]; do
    member="${member#./}"
  done
  validate_relative_member "$member"
  [[ -z "${MANIFEST_FILES[$member]+x}" ]] || die "manifest contains a duplicate path: $member"
  MANIFEST_FILES["$member"]=1
  MANIFEST_COUNT=$((MANIFEST_COUNT + 1))
done < "$BUNDLE/MANIFEST.sha256"

ACTUAL_COUNT=0
while IFS= read -r -d '' member; do
  validate_relative_member "$member"
  [[ -n "${MANIFEST_FILES[$member]+x}" ]] || die "bundle contains a file omitted from the manifest: $member"
  ACTUAL_COUNT=$((ACTUAL_COUNT + 1))
done < <(cd -- "$BUNDLE" && find . ! -type d ! -path './MANIFEST.sha256' -printf '%P\0')
[[ "$ACTUAL_COUNT" -eq "$MANIFEST_COUNT" ]] || die "manifest does not list every bundle file"

printf 'pqagent-import: verifying SHA-256 manifest\n' >&2
(
  cd -- "$BUNDLE"
  sha256sum -c --strict MANIFEST.sha256 >/dev/null
) || die "bundle checksum verification failed"

declare -A ROLE_INDEX=()
LAYOUT_ROLES=()
LAYOUT_KINDS=()
LAYOUT_PATHS=()
LAYOUT_MEMBERS=()

while IFS=$'\t' read -r role kind original_path member extra; do
  [[ -z "${extra:-}" && -n "$role" && -n "$kind" && -n "$original_path" && -n "$member" ]] ||
    die "layout metadata contains a malformed row"
  case "$role" in
    image|repo|deploy|config|workspace|state|frp|rollback-runtime|rollback-state|rollback-scripts) ;;
    *) die "layout metadata contains an unknown role: $role" ;;
  esac
  [[ -z "${ROLE_INDEX[$role]+x}" ]] || die "layout metadata contains duplicate role '$role'"
  [[ "$original_path" == /* && "$original_path" != / && "$original_path" != *$'\n'* ]] ||
    die "layout path for '$role' is not an absolute non-root path"
  case "$original_path/" in
    */../*) die "layout path for '$role' contains a parent-directory component" ;;
  esac
  validate_relative_member "$member"

  index="${#LAYOUT_ROLES[@]}"
  ROLE_INDEX["$role"]="$index"
  LAYOUT_ROLES+=("$role")
  LAYOUT_KINDS+=("$kind")
  LAYOUT_PATHS+=("$original_path")
  LAYOUT_MEMBERS+=("$member")
done < "$BUNDLE/metadata/layout.tsv"

for role in repo deploy config workspace state frp; do
  require_role_index "$role"
done
require_role_index image

IMAGE_INDEX="${ROLE_INDEX[image]}"
[[ "${LAYOUT_KINDS[$IMAGE_INDEX]}" == file ]] || die "image layout entry has the wrong kind"
[[ "${LAYOUT_MEMBERS[$IMAGE_INDEX]}" == image/* ]] || die "image archive is outside the image directory"
[[ -n "${MANIFEST_FILES[metadata/image.tsv]+x}" && -n "${MANIFEST_FILES[metadata/layout.tsv]+x}" ]] ||
  die "manifest does not cover the bundle metadata"

IMAGE_NAME=""
IMAGE_ID=""
IMAGE_PLATFORM=""
IMAGE_MEMBER=""
while IFS=$'\t' read -r key value extra; do
  [[ -z "${extra:-}" ]] || die "image metadata contains a malformed row"
  if [[ "$key" == metric || -z "$key" ]]; then
    continue
  fi
  [[ -n "$value" ]] || die "image metadata contains an empty value"
  case "$key" in
    name)
      [[ -z "$IMAGE_NAME" ]] || die "image metadata repeats 'name'"
      IMAGE_NAME="$value"
      ;;
    id)
      [[ -z "$IMAGE_ID" ]] || die "image metadata repeats 'id'"
      IMAGE_ID="$value"
      ;;
    platform)
      [[ -z "$IMAGE_PLATFORM" ]] || die "image metadata repeats 'platform'"
      IMAGE_PLATFORM="$value"
      ;;
    archive)
      [[ -z "$IMAGE_MEMBER" ]] || die "image metadata repeats 'archive'"
      IMAGE_MEMBER="$value"
      ;;
    *) die "image metadata contains an unknown field: $key" ;;
  esac
done < "$BUNDLE/metadata/image.tsv"

[[ -n "$IMAGE_NAME" && "$IMAGE_ID" =~ ^sha256:[0-9a-f]{64}$ ]] || die "image metadata has an invalid name or ID"
[[ "$IMAGE_PLATFORM" == linux/amd64 ]] || die "image metadata must describe a linux/amd64 image"
[[ "$IMAGE_MEMBER" == "${LAYOUT_MEMBERS[$IMAGE_INDEX]}" ]] || die "image metadata and layout name different archives"
[[ -f "$BUNDLE/$IMAGE_MEMBER" ]] || die "image archive is missing from the bundle"

declare -A SEEN_DESTINATION=()
for index in "${!LAYOUT_ROLES[@]}"; do
  role="${LAYOUT_ROLES[$index]}"
  [[ "${LAYOUT_KINDS[$index]}" == file && "$role" == image ]] && continue
  [[ "${LAYOUT_KINDS[$index]}" == tree ]] || die "layout role '$role' has an unknown kind"
  [[ "${LAYOUT_MEMBERS[$index]}" == roles/*.tar ]] || die "tree archive for '$role' is outside the roles directory"
  [[ -f "$BUNDLE/${LAYOUT_MEMBERS[$index]}" ]] || die "tree archive for '$role' is missing"
  [[ -z "${SEEN_DESTINATION[${LAYOUT_PATHS[$index]}]+x}" ]] ||
    die "layout metadata assigns two roles to ${LAYOUT_PATHS[$index]}"
  SEEN_DESTINATION["${LAYOUT_PATHS[$index]}"]="$index"
done

printf 'pqagent-import: manifest and bundle metadata verified\n' >&2
if [[ "$VERIFY_ONLY" == true ]]; then
  printf 'pqagent-import: verify-only completed; no files, images, or services were changed\n'
  exit 0
fi

[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] ||
  die "target must run Linux on x86_64"

if [[ -z "$TARGET_ROOT" ]]; then
  TARGET_ROOT=""
else
  TARGET_ROOT="$(realpath -m -- "$TARGET_ROOT")"
  [[ "$TARGET_ROOT" != / ]] || TARGET_ROOT=""
fi

destination_for() {
  local original_path="$1"
  if [[ -z "$TARGET_ROOT" ]]; then
    printf '%s' "$original_path"
  else
    printf '%s%s' "${TARGET_ROOT%/}" "$original_path"
  fi
}

ROLE_TARGETS=()
if [[ "$SKIP_RESTORE" == false ]]; then
  for index in "${!LAYOUT_ROLES[@]}"; do
    role="${LAYOUT_ROLES[$index]}"
    [[ "${LAYOUT_KINDS[$index]}" == tree ]] || continue
    destination="$(destination_for "${LAYOUT_PATHS[$index]}")"
    ROLE_TARGETS[$index]="$destination"
    if [[ -e "$destination" || -L "$destination" ]]; then
      [[ ! -L "$destination" && -d "$destination" ]] || die "destination exists and is not a directory: $destination"
      [[ -z "$(find "$destination" -mindepth 1 -maxdepth 1 -print -quit)" ]] ||
        die "refusing to overwrite non-empty destination for '$role': $destination"
    fi
  done

  for index in "${!LAYOUT_ROLES[@]}"; do
    role="${LAYOUT_ROLES[$index]}"
    [[ "${LAYOUT_KINDS[$index]}" == tree ]] || continue
    destination="${ROLE_TARGETS[$index]}"
    printf 'pqagent-import: restoring %s to %s\n' "$role" "$destination" >&2
    mkdir -p -- "$destination"
    tar_options=(--no-same-owner -p --no-wildcards)
    for other_index in "${!LAYOUT_ROLES[@]}"; do
      [[ "${LAYOUT_KINDS[$other_index]}" == tree && "$other_index" -ne "$index" ]] || continue
      other_destination="${ROLE_TARGETS[$other_index]}"
      case "$other_destination" in
        "$destination"/*)
          relative_destination="${other_destination#"$destination"/}"
          tar_options+=("--exclude=./$relative_destination")
          ;;
      esac
    done
    tar "${tar_options[@]}" -C "$destination" -xf "$BUNDLE/${LAYOUT_MEMBERS[$index]}"
  done
fi

require_restored_path() {
  local role="$1"
  local relative_path="$2"
  local index="${ROLE_INDEX[$role]}"
  local target="${ROLE_TARGETS[$index]}"
  [[ -e "$target/$relative_path" ]] || die "restored $role is missing $relative_path"
}

if [[ "$SKIP_RESTORE" == false ]]; then
  REPO_TARGET="${ROLE_TARGETS[${ROLE_INDEX[repo]}]}"
  DEPLOY_TARGET="${ROLE_TARGETS[${ROLE_INDEX[deploy]}]}"
  CONFIG_TARGET="${ROLE_TARGETS[${ROLE_INDEX[config]}]}"
  WORKSPACE_TARGET="${ROLE_TARGETS[${ROLE_INDEX[workspace]}]}"
  STATE_TARGET="${ROLE_TARGETS[${ROLE_INDEX[state]}]}"
  FRP_TARGET="${ROLE_TARGETS[${ROLE_INDEX[frp]}]}"

  require_restored_path repo apps/cli/lib/bin.js
  require_restored_path repo packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml
  require_restored_path repo deploy/pqagent-web/run.sh
  require_restored_path repo deploy/pqagent-web/entrypoint.mjs
  require_restored_path repo deploy/pqagent-web/verify.mjs
  require_restored_path deploy entrypoint.mjs
  require_restored_path deploy prompt.txt
  require_restored_path deploy bin/node
  require_restored_path config model.json
  [[ -d "$WORKSPACE_TARGET/input" && -d "$WORKSPACE_TARGET/results" ]] ||
    die "restored workspace must contain input and results directories"
  [[ -d "$STATE_TARGET" ]] || die "restored state directory is missing"

  skills_target="$REPO_TARGET/packages/cryptanalysis/skill-cryptanalysis/assets"
  [[ -d "$skills_target" ]] || die "restored cryptanalysis skills directory is missing"
  skill_count="$(find "$skills_target" -mindepth 1 -maxdepth 1 -type d | wc -l)"
  [[ "$skill_count" -eq 12 ]] || die "expected 12 restored cryptanalysis skill directories, found $skill_count"
  while IFS= read -r -d '' skill_dir; do
    [[ -f "$skill_dir/SKILL.md" ]] || die "restored skill is missing SKILL.md: $(basename -- "$skill_dir")"
  done < <(find "$skills_target" -mindepth 1 -maxdepth 1 -type d -print0)

  [[ -x "$DEPLOY_TARGET/bin/node" ]] || die "copied Node executable is missing or not executable"
  node_version="$("$DEPLOY_TARGET/bin/node" --version 2>/dev/null)" || die "copied Node executable cannot run"
  [[ "$node_version" == v24.* ]] || die "copied Node executable must be Node 24, found $node_version"
  [[ -x "$REPO_TARGET/deploy/pqagent-web/run.sh" ]] || die "deployment launcher is not executable"

  chmod 0700 -- "$CONFIG_TARGET"
  if [[ -e "$CONFIG_TARGET/api-key" || -L "$CONFIG_TARGET/api-key" ]]; then
    [[ -f "$CONFIG_TARGET/api-key" && ! -L "$CONFIG_TARGET/api-key" ]] ||
      die "restored api-key must be a regular file"
    chmod 0600 -- "$CONFIG_TARGET/api-key"
  fi
  [[ -f "$FRP_TARGET/frpc.toml" && ! -L "$FRP_TARGET/frpc.toml" ]] ||
    die "restored frpc.toml must be a regular file"
  chmod 0600 -- "$FRP_TARGET/frpc.toml"
  if [[ -e "$FRP_TARGET/frps" || -L "$FRP_TARGET/frps" ]]; then
    [[ -f "$FRP_TARGET/frps" && ! -L "$FRP_TARGET/frps" && -x "$FRP_TARGET/frps" ]] ||
      die "restored frps must be an executable regular file"
  fi

  if [[ "$SKIP_PROBE" == false ]]; then
    probe_binary="$REPO_TARGET/native/system/packages/linux-x64/bin/landlock-run"
    if [[ ! -x "$probe_binary" ]]; then
      probe_binary="$DEPLOY_TARGET/bin/landlock-run"
    fi
    [[ -x "$probe_binary" ]] || die "no executable landlock-run was restored"
    "$probe_binary" --probe >/dev/null || die "Landlock probe failed; use a Landlock-capable Linux kernel"
    printf 'pqagent-import: Landlock probe passed\n' >&2
  else
    printf 'pqagent-import: Landlock probe skipped\n' >&2
  fi
fi

if [[ "$SKIP_DOCKER" == false ]]; then
  command -v docker >/dev/null 2>&1 || die "Docker is required to load the image"
  docker_version="$(docker version --format '{{.Server.Version}}' 2>/dev/null)" ||
    die "Docker daemon is unavailable"
  docker_major="${docker_version%%.*}"
  [[ "$docker_major" =~ ^[0-9]+$ && "$docker_major" -ge 24 ]] ||
    die "Docker 24 or newer is required, found '$docker_version'"

  printf 'pqagent-import: loading %s\n' "$IMAGE_NAME" >&2
  if ! gzip -dc -- "$BUNDLE/$IMAGE_MEMBER" | docker load >/dev/null; then
    die "Docker could not load the image archive"
  fi

  actual_image_id="$(docker image inspect --format '{{.Id}}' "$IMAGE_NAME" 2>/dev/null)" ||
    die "loaded image '$IMAGE_NAME' could not be inspected"
  actual_platform="$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$IMAGE_NAME" 2>/dev/null)" ||
    die "loaded image '$IMAGE_NAME' has no readable platform"
  [[ "$actual_image_id" == "$IMAGE_ID" ]] ||
    die "loaded image ID does not match the bundle metadata"
  [[ "$actual_platform" == "$IMAGE_PLATFORM" ]] ||
    die "loaded image platform is '$actual_platform', expected '$IMAGE_PLATFORM'"
  printf 'pqagent-import: image ID and linux/amd64 platform verified\n' >&2
else
  printf 'pqagent-import: Docker load and image check skipped\n' >&2
fi

if [[ "$SKIP_RESTORE" == false ]]; then
  run_script="$REPO_TARGET/deploy/pqagent-web/run.sh"
  deploy_scripts="$REPO_TARGET/deploy/pqagent-web"
  landlock_source="$REPO_TARGET/native/system/packages/linux-x64/bin/landlock-run"
  if [[ ! -x "$landlock_source" ]]; then
    landlock_source="$DEPLOY_TARGET/bin/landlock-run"
  fi

  printf '\nNext application start command (not run by this script):\n'
  printf '%q start --repo %q --deploy-dir %q --config-dir %q --state-dir %q --input-dir %q --results-dir %q --node-bin %q --landlock-bin %q\n' \
    "$run_script" "$REPO_TARGET" "$deploy_scripts" "$CONFIG_TARGET" "$STATE_TARGET" \
    "$WORKSPACE_TARGET/input" "$WORKSPACE_TARGET/results" "$DEPLOY_TARGET/bin/node" "$landlock_source"
  printf '\nAfter start, verify locally (the URL and logs contain a fresh launch token):\n'
  printf '%q status\n' "$run_script"
  printf '%q verify --state-dir %q\n' "$run_script" "$STATE_TARGET"
  printf 'curl --cacert <trusted-or-self-signed-certificate> -o /dev/null -w "%%{http_code}\\n" https://pqagent.cryptollm.net/\n'
  printf '\nfrpc, nginx, Docker, DNS, and certificates were not changed. Start frpc only as part of the chosen cutover.\n'
fi
