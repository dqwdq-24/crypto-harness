#!/usr/bin/env bash
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
DEFAULT_REPO="$(cd -- "$SCRIPT_DIR/../../.." && pwd -P)"
DELIVERY="/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker"

die() {
  printf 'pqagent-export: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<EOF
Usage: export-bundle.sh --output DIR [options]

Create a protected target-server transfer bundle. The bundle contains the model
credential and is written with umask 077. The destination must be outside every
source path and must be absent or an earlier bundle replaced with --force.

Options:
  --output DIR             new protected bundle directory (required)
  --force                  replace a previous target-server bundle
  --repo PATH              Crypto Harness checkout (default: $DEFAULT_REPO)
  --image-archive PATH     compressed image archive
  --image-sha256 FILE      checksum file (default: IMAGE_SHA256SUMS beside image)
  --image NAME             Docker image name
  --image-id ID            expected Docker image ID (default: image.id beside image)
  --manifest-id ID         image manifest ID (default: image.manifest.id when present)
  --platform OS/ARCH       expected platform (default: linux/amd64)
  --config PATH            config directory containing model.json and optional api-key
  --state PATH             new runtime state directory
  --workspace PATH         directory containing input/ and results/
  --node-bin PATH          Node 24 source binary
  --landlock-bin PATH      landlock-run source binary
  --skip-runtime-validation  skip staged CLI checks (small fixture tests only)
  -h, --help               show this help

Before copying the image, the script verifies its archive against the selected
SHA-256 file. It verifies source and copied digests and records both the image
ID and manifest ID without printing credentials or container environments.
EOF
}

require_value() {
  [[ $# -ge 2 && -n "$2" ]] || die "$1 requires a value"
}

require_directory() {
  [[ -d "$1" && ! -L "$1" ]] || die "$2 is not a non-symlink directory: $1"
  realpath -e -- "$1"
}

for command_name in awk basename chmod cp cut dirname du find install mkdir mktemp mv realpath rm sha256sum tar wc; do
  command -v "$command_name" >/dev/null 2>&1 || die "required command is unavailable: $command_name"
done

OUTPUT=""
FORCE=false
REPO_SOURCE="$DEFAULT_REPO"
IMAGE_ARCHIVE="$DELIVERY/pqagent-security-2026.10.20-web-r2.tar.gz"
IMAGE_SUMS=""
IMAGE_NAME="pqagent-security:2026.10.20-web-r2"
IMAGE_ID=""
MANIFEST_ID=""
PLATFORM="linux/amd64"
CONFIG_SOURCE="$DELIVERY/config"
STATE_SOURCE="/home/xuanzhi/code/crypto-harness-deploy/state"
WORKSPACE_SOURCE="$DELIVERY/workspace"
NODE_BIN="/tmp/crypto-harness-toolchain.DmwrtA/bin/node"
LANDLOCK_BIN="$DEFAULT_REPO/native/system/packages/linux-x64/bin/landlock-run"
SKIP_RUNTIME_VALIDATION=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --output) require_value "$@"; OUTPUT="$2"; shift 2 ;;
    --force) FORCE=true; shift ;;
    --repo) require_value "$@"; REPO_SOURCE="$2"; shift 2 ;;
    --image-archive) require_value "$@"; IMAGE_ARCHIVE="$2"; shift 2 ;;
    --image-sha256) require_value "$@"; IMAGE_SUMS="$2"; shift 2 ;;
    --image) require_value "$@"; IMAGE_NAME="$2"; shift 2 ;;
    --image-id) require_value "$@"; IMAGE_ID="$2"; shift 2 ;;
    --manifest-id) require_value "$@"; MANIFEST_ID="$2"; shift 2 ;;
    --platform) require_value "$@"; PLATFORM="$2"; shift 2 ;;
    --config) require_value "$@"; CONFIG_SOURCE="$2"; shift 2 ;;
    --state) require_value "$@"; STATE_SOURCE="$2"; shift 2 ;;
    --workspace) require_value "$@"; WORKSPACE_SOURCE="$2"; shift 2 ;;
    --node-bin) require_value "$@"; NODE_BIN="$2"; shift 2 ;;
    --landlock-bin) require_value "$@"; LANDLOCK_BIN="$2"; shift 2 ;;
    --skip-runtime-validation) SKIP_RUNTIME_VALIDATION=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown option '$1'; run --help" ;;
  esac
done

[[ -n "$OUTPUT" ]] || die "--output is required; run --help"
[[ -f "$IMAGE_ARCHIVE" && ! -L "$IMAGE_ARCHIVE" ]] ||
  die "image archive is not a regular file: $IMAGE_ARCHIVE"
if [[ -z "$IMAGE_SUMS" ]]; then
  IMAGE_SUMS="$(dirname -- "$IMAGE_ARCHIVE")/IMAGE_SHA256SUMS"
fi
[[ -f "$IMAGE_SUMS" && ! -L "$IMAGE_SUMS" ]] ||
  die "image checksum file is not a regular file: $IMAGE_SUMS"
[[ -f "$NODE_BIN" && -x "$NODE_BIN" ]] || die "Node executable is unavailable: $NODE_BIN"
[[ -f "$LANDLOCK_BIN" && -x "$LANDLOCK_BIN" ]] || die "landlock-run is unavailable: $LANDLOCK_BIN"
[[ "$IMAGE_NAME" != *$'\t'* && "$IMAGE_NAME" != *$'\n'* && -n "$IMAGE_NAME" ]] ||
  die "image name is empty or contains a control separator"
[[ "$PLATFORM" == linux/amd64 ]] || die "only linux/amd64 is supported"

REPO_SOURCE="$(require_directory "$REPO_SOURCE" "repository")"
CONFIG_SOURCE="$(require_directory "$CONFIG_SOURCE" "config")"
STATE_SOURCE="$(require_directory "$STATE_SOURCE" "state")"
WORKSPACE_SOURCE="$(require_directory "$WORKSPACE_SOURCE" "workspace")"
IMAGE_ARCHIVE="$(realpath -e -- "$IMAGE_ARCHIVE")"
IMAGE_SUMS="$(realpath -e -- "$IMAGE_SUMS")"
NODE_BIN="$(realpath -e -- "$NODE_BIN")"
LANDLOCK_BIN="$(realpath -e -- "$LANDLOCK_BIN")"
IMAGE_BASENAME="$(basename -- "$IMAGE_ARCHIVE")"

if [[ -z "$IMAGE_ID" ]]; then
  id_file="$(dirname -- "$IMAGE_ARCHIVE")/image.id"
  [[ -f "$id_file" && ! -L "$id_file" ]] ||
    die "--image-id is required because image.id was not found beside the archive"
  IFS= read -r IMAGE_ID < "$id_file" || true
fi
[[ "$IMAGE_ID" =~ ^sha256:[0-9a-f]{64}$ ]] || die "image ID must be sha256 followed by 64 lowercase hex characters"
if [[ -z "$MANIFEST_ID" ]]; then
  manifest_file="$(dirname -- "$IMAGE_ARCHIVE")/image.manifest.id"
  if [[ -f "$manifest_file" && ! -L "$manifest_file" ]]; then
    IFS= read -r MANIFEST_ID < "$manifest_file" || true
  fi
fi
[[ -z "$MANIFEST_ID" || "$MANIFEST_ID" =~ ^sha256:[0-9a-f]{64}$ ]] ||
  die "manifest ID must be sha256 followed by 64 lowercase hex characters"

OUTPUT="$(realpath -m -- "$OUTPUT")"
[[ "$OUTPUT" != / ]] || die "refusing to use / as the bundle destination"
SOURCE_PATHS=("$REPO_SOURCE" "$CONFIG_SOURCE" "$STATE_SOURCE" "$WORKSPACE_SOURCE" "$IMAGE_ARCHIVE" "$IMAGE_SUMS" "$NODE_BIN" "$LANDLOCK_BIN")
for source_path in "${SOURCE_PATHS[@]}"; do
  [[ "$source_path" != *$'\t'* && "$source_path" != *$'\n'* ]] ||
    die "source path contains a tab or newline"
  if [[ "$OUTPUT" == "$source_path" || "$OUTPUT" == "$source_path/"* || "$source_path" == "$OUTPUT/"* ]]; then
    die "bundle destination overlaps a source: $OUTPUT and $source_path"
  fi
done

if [[ -e "$OUTPUT" || -L "$OUTPUT" ]]; then
  [[ ! -L "$OUTPUT" && -d "$OUTPUT" ]] || die "bundle destination is not a plain directory: $OUTPUT"
  if [[ -n "$(find "$OUTPUT" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
    [[ "$FORCE" == true ]] || die "bundle destination is not empty; pass --force to replace it: $OUTPUT"
    [[ -f "$OUTPUT/metadata/format.tsv" && -f "$OUTPUT/MANIFEST.sha256" ]] ||
      die "refusing --force for a directory that is not a previous target-server bundle"
  fi
fi

expected_count="$(awk -v name="$IMAGE_BASENAME" '$2 == name { count += 1 } END { print count + 0 }' "$IMAGE_SUMS")"
[[ "$expected_count" -eq 1 ]] ||
  die "checksum file must contain exactly one SHA-256 entry for $IMAGE_BASENAME"
expected_digest="$(awk -v name="$IMAGE_BASENAME" '$2 == name { print $1 }' "$IMAGE_SUMS")"
[[ "$expected_digest" =~ ^[0-9a-f]{64}$ ]] ||
  die "checksum file must contain exactly one SHA-256 entry for $IMAGE_BASENAME"
printf 'pqagent-export: verifying source image SHA-256 (this reads the full archive)\n' >&2
source_digest="$(sha256sum -- "$IMAGE_ARCHIVE" | awk '{print $1}')"
[[ "$source_digest" == "$expected_digest" ]] ||
  die "source image SHA-256 does not match $IMAGE_SUMS"

OUTPUT_PARENT="$(dirname -- "$OUTPUT")"
mkdir -p -- "$OUTPUT_PARENT"
OUTPUT_PARENT="$(realpath -e -- "$OUTPUT_PARENT")"
OUTPUT="$OUTPUT_PARENT/$(basename -- "$OUTPUT")"
STAGE="$(mktemp -d "$OUTPUT_PARENT/.pqagent-bundle.stage.XXXXXX")"
RUNTIME_TREE="$STAGE/.runtime-tree"
cleanup() {
  if [[ -n "${STAGE:-}" && -d "$STAGE" ]]; then rm -rf -- "$STAGE"; fi
}
trap cleanup EXIT
mkdir -p -- "$STAGE/image" "$STAGE/metadata" "$STAGE/roles" "$STAGE/scripts"

printf 'pqagent-export: copying compressed image with reflink when supported\n' >&2
cp --reflink=auto -- "$IMAGE_ARCHIVE" "$STAGE/image/$IMAGE_BASENAME"
chmod 0600 -- "$STAGE/image/$IMAGE_BASENAME"
copied_digest="$(sha256sum -- "$STAGE/image/$IMAGE_BASENAME" | awk '{print $1}')"
[[ "$copied_digest" == "$expected_digest" ]] ||
  die "copied image SHA-256 does not match its source"

printf 'pqagent-export: packaging pruned runtime\n' >&2
package_args=(
  "$SCRIPT_DIR/package-runtime.mjs"
  --repo "$REPO_SOURCE"
  --output "$RUNTIME_TREE"
  --node-bin "$NODE_BIN"
  --landlock-bin "$LANDLOCK_BIN"
)
if [[ "$SKIP_RUNTIME_VALIDATION" == true ]]; then package_args+=(--skip-validation); fi
"$NODE_BIN" "${package_args[@]}"

tar_options=(--exclude='*/login-url.txt' --exclude='./login-url.txt' --exclude='node_modules/.cache')
tar "${tar_options[@]}" -C "$RUNTIME_TREE" -cf "$STAGE/roles/runtime.tar" .
rm -rf -- "$RUNTIME_TREE"

printf 'pqagent-export: archiving config, state, and workspace without displaying contents\n' >&2
tar "${tar_options[@]}" -C "$CONFIG_SOURCE" -cf "$STAGE/roles/config.tar" .
tar "${tar_options[@]}" -C "$STATE_SOURCE" -cf "$STAGE/roles/state.tar" .
tar "${tar_options[@]}" -C "$WORKSPACE_SOURCE" -cf "$STAGE/roles/workspace.tar" .
chmod 0600 -- "$STAGE"/roles/*.tar

install -m 0755 -- "$SCRIPT_DIR"/lib.sh "$SCRIPT_DIR"/import-bundle.sh \
  "$SCRIPT_DIR"/start.sh "$SCRIPT_DIR"/stop.sh "$SCRIPT_DIR"/status.sh \
  "$SCRIPT_DIR"/url.sh "$SCRIPT_DIR"/verify.sh \
  "$SCRIPT_DIR"/apply-chat-nginx.sh "$SCRIPT_DIR"/rollback.sh "$STAGE/scripts/"
install -m 0644 -- "$SCRIPT_DIR/chat.cryptollm.net.conf" "$STAGE/scripts/chat.cryptollm.net.conf"
install -m 0644 -- "$SCRIPT_DIR/bundle-README.md" "$STAGE/README.md"
chmod 0700 -- "$STAGE/scripts"

printf 'format\tpqagent-target-bundle-v1\n' > "$STAGE/metadata/format.tsv"
{
  printf 'role\tkind\ttarget\tarchive\n'
  printf 'image\tfile\tdocker:%s\timage/%s\n' "$IMAGE_NAME" "$IMAGE_BASENAME"
  printf 'runtime\ttree\t/opt/crypto-harness\troles/runtime.tar\n'
  printf 'config\ttree\t/srv/pqagent/config\troles/config.tar\n'
  printf 'state\ttree\t/srv/pqagent/state\troles/state.tar\n'
  printf 'workspace\ttree\t/srv/pqagent/workspace\troles/workspace.tar\n'
} > "$STAGE/metadata/layout.tsv"
{
  printf 'name\t%s\n' "$IMAGE_NAME"
  printf 'id\t%s\n' "$IMAGE_ID"
  [[ -z "$MANIFEST_ID" ]] || printf 'manifest_id\t%s\n' "$MANIFEST_ID"
  printf 'platform\t%s\n' "$PLATFORM"
  printf 'archive\t%s\n' "image/$IMAGE_BASENAME"
  printf 'sha256\t%s\n' "$expected_digest"
} > "$STAGE/metadata/image.tsv"

(
  cd -- "$STAGE"
  find . -type f ! -path './MANIFEST.sha256' -print0 |
    LC_ALL=C sort -z |
    xargs -0 sha256sum > MANIFEST.sha256
)
chmod 0600 -- "$STAGE/MANIFEST.sha256"

PREVIOUS=""
if [[ -e "$OUTPUT" ]]; then
  if [[ -z "$(find "$OUTPUT" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
    rmdir -- "$OUTPUT"
  else
    PREVIOUS="$(mktemp -d "${OUTPUT}.previous.XXXXXX")"
    rmdir -- "$PREVIOUS"
    mv -- "$OUTPUT" "$PREVIOUS"
  fi
fi
if ! mv -- "$STAGE" "$OUTPUT"; then
  [[ -z "$PREVIOUS" ]] || mv -- "$PREVIOUS" "$OUTPUT"
  die "could not publish the new bundle; the previous bundle was retained"
fi
STAGE=""
trap - EXIT
if [[ -n "$PREVIOUS" ]]; then
  rm -rf -- "$PREVIOUS"
fi

bundle_bytes="$(du -sb -- "$OUTPUT" | awk '{print $1}')"
bundle_human="$(du -sh -- "$OUTPUT" | awk '{print $1}')"
printf 'pqagent-export: created %s\n' "$OUTPUT"
printf 'pqagent-export: total %s (%s bytes); verify with: (cd %q && sha256sum -c MANIFEST.sha256)\n' \
  "$bundle_human" "$bundle_bytes" "$OUTPUT"
