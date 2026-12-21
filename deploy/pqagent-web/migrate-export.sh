#!/usr/bin/env bash
set -euo pipefail

umask 077

die() {
  printf 'pqagent-export: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Usage: migrate-export.sh --output DIR [options]

Create a self-contained migration bundle. Directory contents are stored as
tar archives that preserve symlinks, permissions, and hard links; the image
remains a compressed archive. The bundle contains model credentials and the
frpc token, so keep it private.

Sources:
  --image-archive PATH    compressed Docker image archive
                          (default: /home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/pqagent-security-2026.10.20-web-r2.tar.gz)
  --image NAME            expected loaded image name
                          (default: pqagent-security:2026.10.20-web-r2)
  --image-id ID           image ID recorded in the bundle; otherwise Docker
                          image inspect supplies it
  --platform OS/ARCH      image platform recorded in the bundle; otherwise
                          Docker image inspect supplies it
  --repo PATH             Crypto Harness checkout
                          (default: /home/xuanzhi/code/crypto-harness)
  --deploy PATH           manual deployment directory
                          (default: /home/xuanzhi/code/crypto-harness-deploy)
  --config PATH           model configuration directory
                          (default: /home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/config)
  --workspace PATH        input and results directory
                          (default: /home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/workspace)
  --state PATH            new runtime state directory
                          (default: /home/xuanzhi/code/crypto-harness-deploy/state)
  --frp PATH              frp directory; frpc, frps (when present), and frpc.toml are bundled
                          (default: /home/xuanzhi/下载/frp_0.72.0_linux_amd64)

Rollback:
  --include-rollback      also bundle the old Web runtime, state, and scripts
  --rollback-runtime PATH old Web runtime directory
                          (default: /home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/crypto-web-runtime)
  --rollback-state PATH   old Web state directory
                          (default: /home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/state)
  --rollback-scripts PATH old Web scripts directory
                          (default: /home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/deployment)

Output:
  --force                 replace an existing bundle created by this script
  -h, --help              show this help

The destination must be outside every source directory. Stop the old service
before the final export so state and workspace files are a consistent snapshot.
EOF
}

require_value() {
  [[ $# -ge 2 && -n "$2" ]] || die "$1 requires a value"
}

require_directory() {
  local value="$1"
  local label="$2"
  [[ -d "$value" && ! -L "$value" ]] || die "$label is not a directory or is a symbolic link: $value"
  realpath -e -- "$value"
}

validate_no_control_separators() {
  local value="$1"
  local label="$2"
  [[ "$value" != *$'\t'* && "$value" != *$'\n'* ]] || die "$label contains a tab or newline"
}

require_commands() {
  local command_name
  for command_name in awk basename chmod cp dirname du find mkdir mktemp mv realpath rm sha256sum tar xargs; do
    command -v "$command_name" >/dev/null 2>&1 || die "required command is unavailable: $command_name"
  done
}

OUTPUT=""
FORCE=false
INCLUDE_ROLLBACK=false
IMAGE_NAME="pqagent-security:2026.10.20-web-r2"
IMAGE_ARCHIVE="/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/pqagent-security-2026.10.20-web-r2.tar.gz"
IMAGE_ID=""
PLATFORM=""
REPO_SOURCE="/home/xuanzhi/code/crypto-harness"
DEPLOY_SOURCE="/home/xuanzhi/code/crypto-harness-deploy"
CONFIG_SOURCE="/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/config"
WORKSPACE_SOURCE="/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/workspace"
STATE_SOURCE="/home/xuanzhi/code/crypto-harness-deploy/state"
FRP_SOURCE="/home/xuanzhi/下载/frp_0.72.0_linux_amd64"
ROLLBACK_RUNTIME_SOURCE="/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/crypto-web-runtime"
ROLLBACK_STATE_SOURCE="/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/state"
ROLLBACK_SCRIPTS_SOURCE="/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/deployment"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --output)
      require_value "$@"
      OUTPUT="$2"
      shift 2
      ;;
    --image-archive)
      require_value "$@"
      IMAGE_ARCHIVE="$2"
      shift 2
      ;;
    --image)
      require_value "$@"
      IMAGE_NAME="$2"
      shift 2
      ;;
    --image-id)
      require_value "$@"
      IMAGE_ID="$2"
      shift 2
      ;;
    --platform)
      require_value "$@"
      PLATFORM="$2"
      shift 2
      ;;
    --repo)
      require_value "$@"
      REPO_SOURCE="$2"
      shift 2
      ;;
    --deploy)
      require_value "$@"
      DEPLOY_SOURCE="$2"
      shift 2
      ;;
    --config)
      require_value "$@"
      CONFIG_SOURCE="$2"
      shift 2
      ;;
    --workspace)
      require_value "$@"
      WORKSPACE_SOURCE="$2"
      shift 2
      ;;
    --state)
      require_value "$@"
      STATE_SOURCE="$2"
      shift 2
      ;;
    --frp)
      require_value "$@"
      FRP_SOURCE="$2"
      shift 2
      ;;
    --include-rollback)
      INCLUDE_ROLLBACK=true
      shift
      ;;
    --rollback-runtime)
      require_value "$@"
      ROLLBACK_RUNTIME_SOURCE="$2"
      shift 2
      ;;
    --rollback-state)
      require_value "$@"
      ROLLBACK_STATE_SOURCE="$2"
      shift 2
      ;;
    --rollback-scripts)
      require_value "$@"
      ROLLBACK_SCRIPTS_SOURCE="$2"
      shift 2
      ;;
    --force)
      FORCE=true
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

[[ -n "$OUTPUT" ]] || die "--output is required; run --help"
require_commands

[[ -f "$IMAGE_ARCHIVE" && ! -L "$IMAGE_ARCHIVE" ]] || die "image archive is not a regular file or is a symbolic link: $IMAGE_ARCHIVE"
IMAGE_ARCHIVE="$(realpath -e -- "$IMAGE_ARCHIVE")"
IMAGE_BASENAME="$(basename -- "$IMAGE_ARCHIVE")"
[[ "$IMAGE_BASENAME" != . && "$IMAGE_BASENAME" != .. ]] || die "image archive has an invalid filename"
[[ "$IMAGE_NAME" != *$'\t'* && "$IMAGE_NAME" != *$'\n'* ]] || die "image name contains a control separator"

REPO_SOURCE="$(require_directory "$REPO_SOURCE" "repository")"
DEPLOY_SOURCE="$(require_directory "$DEPLOY_SOURCE" "deployment")"
CONFIG_SOURCE="$(require_directory "$CONFIG_SOURCE" "configuration")"
WORKSPACE_SOURCE="$(require_directory "$WORKSPACE_SOURCE" "workspace")"
STATE_SOURCE="$(require_directory "$STATE_SOURCE" "state")"
FRP_SOURCE="$(require_directory "$FRP_SOURCE" "frp")"
[[ -f "$FRP_SOURCE/frpc" && ! -L "$FRP_SOURCE/frpc" ]] ||
  die "frp directory must contain a regular frpc executable"
[[ -f "$FRP_SOURCE/frpc.toml" && ! -L "$FRP_SOURCE/frpc.toml" ]] ||
  die "frp directory must contain a regular frpc.toml file"

ROLE_NAMES=(repo deploy config workspace state frp)
ROLE_PATHS=("$REPO_SOURCE" "$DEPLOY_SOURCE" "$CONFIG_SOURCE" "$WORKSPACE_SOURCE" "$STATE_SOURCE" "$FRP_SOURCE")
ROLE_ARCHIVES=(repo.tar deploy.tar config.tar workspace.tar state.tar frp.tar)

if [[ "$INCLUDE_ROLLBACK" == true ]]; then
  ROLLBACK_RUNTIME_SOURCE="$(require_directory "$ROLLBACK_RUNTIME_SOURCE" "rollback runtime")"
  ROLLBACK_STATE_SOURCE="$(require_directory "$ROLLBACK_STATE_SOURCE" "rollback state")"
  ROLLBACK_SCRIPTS_SOURCE="$(require_directory "$ROLLBACK_SCRIPTS_SOURCE" "rollback scripts")"
  ROLE_NAMES+=(rollback-runtime rollback-state rollback-scripts)
  ROLE_PATHS+=("$ROLLBACK_RUNTIME_SOURCE" "$ROLLBACK_STATE_SOURCE" "$ROLLBACK_SCRIPTS_SOURCE")
  ROLE_ARCHIVES+=(rollback-runtime.tar rollback-state.tar rollback-scripts.tar)
fi

for source_path in "$IMAGE_ARCHIVE" "${ROLE_PATHS[@]}"; do
  validate_no_control_separators "$source_path" "source path"
done

OUTPUT="$(realpath -m -- "$OUTPUT")"
[[ "$OUTPUT" != / ]] || die "refusing to use / as the bundle destination"
for source_path in "$IMAGE_ARCHIVE" "${ROLE_PATHS[@]}"; do
  if [[ "$OUTPUT" == "$source_path" || "$OUTPUT" == "$source_path/"* || "$source_path" == "$OUTPUT/"* ]]; then
    die "bundle destination overlaps a source: $OUTPUT and $source_path"
  fi
done

if [[ -e "$OUTPUT" || -L "$OUTPUT" ]]; then
  [[ ! -L "$OUTPUT" && -d "$OUTPUT" ]] || die "bundle destination exists and is not a directory: $OUTPUT"
  if [[ -n "$(find "$OUTPUT" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
    [[ "$FORCE" == true ]] || die "bundle destination is not empty; pass --force to replace an earlier bundle: $OUTPUT"
    [[ -f "$OUTPUT/MANIFEST.sha256" && -f "$OUTPUT/metadata/layout.tsv" ]] ||
      die "refusing --force because the destination is not a previous migration bundle: $OUTPUT"
  fi
fi

if [[ -z "$IMAGE_ID" || -z "$PLATFORM" ]]; then
  command -v docker >/dev/null 2>&1 || die "Docker is required to discover image metadata; pass --image-id and --platform to work offline"
  if [[ -z "$IMAGE_ID" ]]; then
    IMAGE_ID="$(docker image inspect --format '{{.Id}}' "$IMAGE_NAME" 2>/dev/null)" ||
      die "cannot inspect image '$IMAGE_NAME'; pass --image-id explicitly"
  fi
  if [[ -z "$PLATFORM" ]]; then
    PLATFORM="$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$IMAGE_NAME" 2>/dev/null)" ||
      die "cannot inspect image '$IMAGE_NAME'; pass --platform explicitly"
  fi
fi
[[ "$IMAGE_ID" =~ ^sha256:[0-9a-f]{64}$ ]] || die "image ID must have the form sha256:<64 lowercase hex characters>"
[[ "$PLATFORM" == linux/amd64 ]] || die "only the linux/amd64 image is supported, found '$PLATFORM'"

OUTPUT_PARENT="$(dirname -- "$OUTPUT")"
mkdir -p -- "$OUTPUT_PARENT"
OUTPUT_PARENT="$(realpath -e -- "$OUTPUT_PARENT")"
OUTPUT="$OUTPUT_PARENT/$(basename -- "$OUTPUT")"

STAGE="$(mktemp -d "$OUTPUT_PARENT/.$(basename -- "$OUTPUT").stage.XXXXXX")"
cleanup() {
  if [[ -n "${STAGE:-}" && -d "$STAGE" ]]; then
    rm -rf -- "$STAGE"
  fi
}
trap cleanup EXIT

mkdir -p -- "$STAGE/image" "$STAGE/metadata" "$STAGE/roles"

printf 'pqagent-export: copying the compressed image archive\n' >&2
SOURCE_IMAGE_DIGEST="$(sha256sum -- "$IMAGE_ARCHIVE" | awk '{print $1}')"
cp --reflink=auto -- "$IMAGE_ARCHIVE" "$STAGE/image/$IMAGE_BASENAME"
chmod 0600 -- "$STAGE/image/$IMAGE_BASENAME"
DESTINATION_IMAGE_DIGEST="$(sha256sum -- "$STAGE/image/$IMAGE_BASENAME" | awk '{print $1}')"
[[ "$SOURCE_IMAGE_DIGEST" == "$DESTINATION_IMAGE_DIGEST" ]] ||
  die "copied image archive digest does not match the source"
printf 'pqagent-export: image archive sha256 %s\n' "$DESTINATION_IMAGE_DIGEST" >&2

for index in "${!ROLE_NAMES[@]}"; do
  role="${ROLE_NAMES[$index]}"
  source_path="${ROLE_PATHS[$index]}"
  archive="$STAGE/roles/${ROLE_ARCHIVES[$index]}"
  printf 'pqagent-export: archiving %s\n' "$role" >&2
  if [[ "$role" == frp ]]; then
    frp_files=(frpc frpc.toml)
    if [[ -f "$source_path/frps" && ! -L "$source_path/frps" ]]; then
      frp_files+=(frps)
    fi
    tar --no-wildcards -C "$source_path" -cf "$archive" -- "${frp_files[@]}"
  elif [[ "$role" == deploy ]]; then
    tar_options=(--no-wildcards --exclude=./login-url.txt)
    if [[ "$STATE_SOURCE" == "$DEPLOY_SOURCE/"* ]]; then
      relative_state="${STATE_SOURCE#"$DEPLOY_SOURCE"/}"
      tar_options+=("--exclude=./$relative_state")
    fi
    tar "${tar_options[@]}" -C "$source_path" -cf "$archive" .
  else
    tar -C "$source_path" -cf "$archive" .
  fi
  chmod 0600 -- "$archive"
done

printf 'metric\tvalue\n' > "$STAGE/metadata/image.tsv"
printf 'name\t%s\nid\t%s\nplatform\t%s\narchive\timage/%s\n' \
  "$IMAGE_NAME" "$IMAGE_ID" "$PLATFORM" "$IMAGE_BASENAME" >> "$STAGE/metadata/image.tsv"

printf 'image\tfile\t%s\timage/%s\n' "$IMAGE_ARCHIVE" "$IMAGE_BASENAME" > "$STAGE/metadata/layout.tsv"
for index in "${!ROLE_NAMES[@]}"; do
  printf '%s\ttree\t%s\troles/%s\n' \
    "${ROLE_NAMES[$index]}" "${ROLE_PATHS[$index]}" "${ROLE_ARCHIVES[$index]}" >> "$STAGE/metadata/layout.tsv"
done

(
  cd -- "$STAGE"
  find . -type f ! -path './MANIFEST.sha256' -print0 |
    LC_ALL=C sort -z |
    xargs -0 sha256sum > MANIFEST.sha256
)

BACKUP=""
if [[ -e "$OUTPUT" ]]; then
  BACKUP="$OUTPUT_PARENT/.$(basename -- "$OUTPUT").previous.$$"
  [[ ! -e "$BACKUP" ]] || die "temporary replacement path already exists: $BACKUP"
  mv -- "$OUTPUT" "$BACKUP"
fi
if ! mv -- "$STAGE" "$OUTPUT"; then
  if [[ -n "$BACKUP" && -e "$BACKUP" && ! -e "$OUTPUT" ]]; then
    mv -- "$BACKUP" "$OUTPUT"
  fi
  die "could not publish the completed bundle at $OUTPUT"
fi
STAGE=""
if [[ -n "$BACKUP" ]]; then
  rm -rf -- "$BACKUP"
fi

trap - EXIT
printf 'pqagent-export: bundle ready at %s\n' "$OUTPUT"
du -sh -- "$OUTPUT"
