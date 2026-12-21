#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"

die() {
  printf 'pqagent-web: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<EOF
Usage: $(basename -- "$0") <start|stop|status|logs|url|verify> [options]

Container and deployment:
  --container-name NAME   container name (default: ${CONTAINER_NAME})
  --port PORT             local and container port (default: ${PORT})
  --repo PATH             Crypto Harness checkout (default: ${REPO_DIR})
  --deploy-dir PATH       deployment directory (default: ${DEPLOY_DIR})
  --config-dir PATH       read-only model/API-key directory (default: ${CONFIG_DIR})
  --state-dir PATH        host state directory (default: ${STATE_DIR})
  --input-dir PATH        read-only input directory (default: ${INPUT_DIR})
  --results-dir PATH      writable results directory (default: ${RESULTS_DIR})
  --image IMAGE           container image (default: ${IMAGE})
  --node-bin PATH         host Node 24 executable
  --landlock-bin PATH     source landlock-run executable
  --public-url URL        advertised HTTPS root (default: ${PUBLIC_URL})
  --trusted-hosts LIST    comma-separated trusted Host authorities
  --bind-ip ADDRESS       override the container's concrete bind address

The same settings are available through PQAGENT_CONTAINER_NAME,
PQAGENT_HOST_PORT, PQAGENT_REPO_HOST, PQAGENT_DEPLOY_DIR_HOST,
PQAGENT_CONFIG_DIR, PQAGENT_STATE_DIR_HOST, PQAGENT_INPUT_DIR_HOST,
PQAGENT_RESULTS_DIR_HOST, PQAGENT_IMAGE, PQAGENT_NODE_BIN_HOST,
PQAGENT_LANDLOCK_BIN, PQAGENT_PUBLIC_URL, PQAGENT_TRUSTED_HOSTS, and
PQAGENT_BIND_IP. The API key is read only inside the container and is
never passed through Docker arguments or environment options.
EOF
}

CONTAINER_NAME="${PQAGENT_CONTAINER_NAME:-crypto-harness-web}"
REPO_DIR="${PQAGENT_REPO_HOST:-/home/xuanzhi/code/crypto-harness}"
DEPLOY_DIR="${PQAGENT_DEPLOY_DIR_HOST:-$SCRIPT_DIR}"
CONFIG_DIR="${PQAGENT_CONFIG_DIR:-/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/config}"
STATE_DIR="${PQAGENT_STATE_DIR_HOST:-$DEPLOY_DIR/var/state}"
INPUT_DIR="${PQAGENT_INPUT_DIR_HOST:-$DEPLOY_DIR/var/input}"
RESULTS_DIR="${PQAGENT_RESULTS_DIR_HOST:-$DEPLOY_DIR/var/results}"
PORT="${PQAGENT_HOST_PORT:-18080}"
IMAGE="${PQAGENT_IMAGE:-pqagent-security:2026.10.20-web-r2}"
NODE_BIN_HOST="${PQAGENT_NODE_BIN_HOST:-}"
LANDLOCK_SOURCE="${PQAGENT_LANDLOCK_BIN:-}"
PUBLIC_URL="${PQAGENT_PUBLIC_URL:-https://pqagent.cryptollm.net/}"
TRUSTED_HOSTS="${PQAGENT_TRUSTED_HOSTS:-pqagent.cryptollm.net,8.137.78.198,10.144.144.3,192.168.3.19,172.17.0.1,localhost,127.0.0.1}"
BIND_IP="${PQAGENT_BIND_IP:-}"

if [[ $# -eq 0 ]]; then
  usage >&2
  exit 2
fi

COMMAND="$1"
shift
case "$COMMAND" in
  start|stop|status|logs|url|verify) ;;
  -h|--help|help)
    usage
    exit 0
    ;;
  *)
    die "unknown subcommand '$COMMAND'; run --help"
    ;;
esac

while [[ $# -gt 0 ]]; do
  argument="$1"
  case "$argument" in
    --*=*)
      option_name="${argument%%=*}"
      option_value="${argument#*=}"
      shift
      ;;
    --*)
      option_name="$argument"
      [[ $# -ge 2 ]] || die "$option_name requires a value"
      option_value="$2"
      shift 2
      ;;
    *)
      die "unexpected argument '$argument'"
      ;;
  esac
  case "$option_name" in
    --container-name) CONTAINER_NAME="$option_value" ;;
    --port) PORT="$option_value" ;;
    --repo) REPO_DIR="$option_value" ;;
    --deploy-dir) DEPLOY_DIR="$option_value" ;;
    --config-dir) CONFIG_DIR="$option_value" ;;
    --state-dir) STATE_DIR="$option_value" ;;
    --input-dir) INPUT_DIR="$option_value" ;;
    --results-dir) RESULTS_DIR="$option_value" ;;
    --image) IMAGE="$option_value" ;;
    --node-bin) NODE_BIN_HOST="$option_value" ;;
    --landlock-bin) LANDLOCK_SOURCE="$option_value" ;;
    --public-url) PUBLIC_URL="$option_value" ;;
    --trusted-hosts) TRUSTED_HOSTS="$option_value" ;;
    --bind-ip) BIND_IP="$option_value" ;;
    *) die "unknown option '$option_name'" ;;
  esac
done

validate_port() {
  [[ "$PORT" =~ ^[0-9]+$ ]] || die "--port must be an integer from 1 to 65535"
  [[ ${#PORT} -le 5 ]] || die "--port must be an integer from 1 to 65535"
  (( 10#$PORT >= 1 && 10#$PORT <= 65535 )) || die "--port must be an integer from 1 to 65535"
  PORT="$((10#$PORT))"
}

existing_directory() {
  local value="$1"
  local label="$2"
  [[ -d "$value" ]] || die "$label does not exist or is not a directory: $value"
  (cd -- "$value" && pwd -P)
}

require_docker() {
  command -v docker >/dev/null 2>&1 || die "docker is not available on PATH"
}

resolve_node_bin() {
  local candidate
  local version
  local candidates=()
  if [[ -n "$NODE_BIN_HOST" ]]; then
    candidates+=("$NODE_BIN_HOST")
  else
    candidates+=(
      "/tmp/crypto-harness-toolchain.DmwrtA/bin/node"
      "$DEPLOY_DIR/bin/node"
      "$REPO_DIR/deploy/bin/node"
    )
  fi
  for candidate in "${candidates[@]}"; do
    [[ -f "$candidate" && -x "$candidate" ]] || continue
    candidate="$(readlink -f -- "$candidate")"
    version="$("$candidate" --version 2>/dev/null)" || continue
    if [[ "$version" != v24.* ]]; then
      if [[ -n "$NODE_BIN_HOST" ]]; then
        die "PQAGENT_NODE_BIN_HOST must be Node 24, found $version at $candidate"
      fi
      continue
    fi
    NODE_BIN="$candidate"
    return 0
  done
  die "Node 24 was not found; set PQAGENT_NODE_BIN_HOST or --node-bin to a Node 24 executable"
}

ensure_landlock() {
  local target="$REPO_DIR/native/system/packages/linux-x64/bin/landlock-run"
  local source="${LANDLOCK_SOURCE}"
  local candidate
  local digest

  if [[ -z "$source" && -x "$target" ]]; then
    LANDLOCK_BIN="$target"
    return 0
  fi
  if [[ -z "$source" ]]; then
    local candidates=(
      "$DEPLOY_DIR/bin/landlock-run"
      "/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/crypto-web-runtime/lib/node_modules/@deepseek-ai/dsh/node_modules/@deepseek-ai/node-addon-system-linux-x64/bin/landlock-run"
    )
    candidate="$(find "$REPO_DIR/node_modules" -path '*/node-addon-system-linux-x64/bin/landlock-run' -type f -print -quit 2>/dev/null || true)"
    [[ -z "$candidate" ]] || candidates+=("$candidate")
    for candidate in "${candidates[@]}"; do
      if [[ -f "$candidate" ]]; then
        source="$candidate"
        break
      fi
    done
  fi
  [[ -n "$source" && -f "$source" ]] || die "landlock-run is missing; set PQAGENT_LANDLOCK_BIN or --landlock-bin to a provided executable"
  source="$(readlink -f -- "$source")"

  if [[ -e "$target" ]]; then
    [[ -f "$target" && -x "$target" ]] || die "existing landlock-run target is not executable: $target"
    cmp -s -- "$source" "$target" || die "refusing to overwrite a different existing landlock-run at $target; compare the binaries or remove the target explicitly"
  else
    mkdir -p -- "$(dirname -- "$target")"
    install -m 0755 -- "$source" "$target"
  fi
  command -v sha256sum >/dev/null 2>&1 || die "sha256sum is required to verify the installed landlock-run"
  digest="$(sha256sum -- "$target" | awk '{print $1}')"
  printf 'pqagent-web: installed Landlock runner %s (sha256 %s)\n' "$target" "$digest" >&2
  LANDLOCK_BIN="$target"
}

start_container() {
  require_docker
  validate_port
  [[ "$CONTAINER_NAME" =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]] || die "invalid container name: $CONTAINER_NAME"
  [[ -n "$IMAGE" ]] || die "image name must not be empty"
  [[ -n "$PUBLIC_URL" ]] || die "public URL must not be empty"

  REPO_DIR="$(existing_directory "$REPO_DIR" "repository")"
  DEPLOY_DIR="$(existing_directory "$DEPLOY_DIR" "deployment")"
  CONFIG_DIR="$(existing_directory "$CONFIG_DIR" "config directory")"

  [[ -f "$REPO_DIR/apps/cli/lib/bin.js" ]] || die "built CLI artifact is missing: $REPO_DIR/apps/cli/lib/bin.js (run the repository build first)"
  [[ -f "$REPO_DIR/packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml" ]] || die "shipped PQAgent overlay is missing under $REPO_DIR"
  [[ -f "$REPO_DIR/packages/cryptanalysis/skill-cryptanalysis/assets/symmetric-cryptography-security-skill/SKILL.md" ]] || die "bundled cryptanalysis skills are missing under $REPO_DIR"
  [[ -f "$DEPLOY_DIR/entrypoint.mjs" && -f "$DEPLOY_DIR/prompt.txt" && -f "$DEPLOY_DIR/verify.mjs" ]] || die "deployment scripts are incomplete under $DEPLOY_DIR"
  [[ -f "$CONFIG_DIR/model.json" ]] || die "model configuration is missing: $CONFIG_DIR/model.json"

  if [[ "$PUBLIC_URL" != https://* ]]; then
    die "--public-url must be an HTTPS URL for the public deployment"
  fi
  if [[ "$TRUSTED_HOSTS" == *$'\n'* || "$TRUSTED_HOSTS" == *$'\r'* ]]; then
    die "trusted hosts must not contain newlines"
  fi
  if [[ -n "$BIND_IP" && "$BIND_IP" =~ [[:space:]] ]]; then
    die "bind IP must not contain whitespace"
  fi

  resolve_node_bin
  ensure_landlock

  mkdir -p -- "$STATE_DIR" "$INPUT_DIR" "$RESULTS_DIR"
  STATE_DIR="$(existing_directory "$STATE_DIR" "state directory")"
  INPUT_DIR="$(existing_directory "$INPUT_DIR" "input directory")"
  RESULTS_DIR="$(existing_directory "$RESULTS_DIR" "results directory")"

  if docker container inspect "$CONTAINER_NAME" >/dev/null 2>&1; then
    local existing_state existing_running existing_managed
    existing_state="$(docker container inspect --format '{{.State.Status}}' "$CONTAINER_NAME")"
    existing_running="$(docker container inspect --format '{{.State.Running}}' "$CONTAINER_NAME")"
    existing_managed="$(docker container inspect --format '{{index .Config.Labels "pqagent-web.managed"}}' "$CONTAINER_NAME")"
    if [[ "$existing_running" == true || "$existing_managed" != true || "$existing_state" != exited ]]; then
      die "container '$CONTAINER_NAME' already exists and is not a stopped launcher-managed container; use status/logs with that name or choose another --container-name"
    fi
    printf 'pqagent-web: replacing stopped launcher-managed container %s; bind-mounted state is preserved\n' "$CONTAINER_NAME" >&2
    docker rm "$CONTAINER_NAME" >/dev/null
  fi
  docker info --format '{{.ServerVersion}}' >/dev/null 2>&1 || die "Docker daemon is unavailable"

  local selinux_suffix=""
  if command -v getenforce >/dev/null 2>&1 && [[ "$(getenforce)" != Disabled ]]; then
    selinux_suffix=",Z"
  fi

  local docker_args=(
    run
    --detach
    --name "$CONTAINER_NAME"
    --init
    --cap-drop ALL
    --security-opt no-new-privileges:true
    --shm-size 2g
    --add-host host.docker.internal:host-gateway
    --publish "127.0.0.1:${PORT}:${PORT}"
    --label pqagent-web.managed=true
    --volume "${NODE_BIN}:/node24:ro"
    --volume "${REPO_DIR}:/repo:ro${selinux_suffix}"
    --volume "${DEPLOY_DIR}:/opt/pqagent-web:ro${selinux_suffix}"
    --volume "${CONFIG_DIR}:/config:ro${selinux_suffix}"
    --volume "${INPUT_DIR}:/workspace/input:ro${selinux_suffix}"
    --volume "${RESULTS_DIR}:/workspace/results:rw${selinux_suffix}"
    --volume "${STATE_DIR}:/state:rw${selinux_suffix}"
    --entrypoint /node24
    --env HOME=/tmp/pqagent-home
    --env TMPDIR=/tmp
    --env PYTHONDONTWRITEBYTECODE=1
    --env PQAGENT_NODE_BIN=/node24
    --env PQAGENT_REPO=/repo
    --env PQAGENT_MODEL_CONFIG=/config/model.json
    --env PQAGENT_API_KEY_FILE=/config/api-key
    --env PQAGENT_STATE_DIR=/state
    --env PQAGENT_WORKSPACE=/workspace/results
    --env "PQAGENT_SERVE_PORT=${PORT}"
    --env "PQAGENT_PUBLIC_URL=${PUBLIC_URL}"
    --env "PQAGENT_TRUSTED_HOSTS=${TRUSTED_HOSTS}"
    --env PQAGENT_SKILLS_ASSET_DIR=/repo/packages/cryptanalysis/skill-cryptanalysis/assets
    --env PQAGENT_PROMPT_FILE=/opt/pqagent-web/prompt.txt
  )
  if [[ -n "$BIND_IP" ]]; then
    docker_args+=(--env "PQAGENT_BIND_IP=${BIND_IP}")
  fi
  docker_args+=(
    "$IMAGE"
    /opt/pqagent-web/entrypoint.mjs
  )

  local container_id
  container_id="$(docker "${docker_args[@]}")"
  printf 'pqagent-web: started %s (%.12s) on 127.0.0.1:%s\n' "$CONTAINER_NAME" "$container_id" "$PORT"
  printf 'pqagent-web: next: %s verify --container-name %q --port %q --state-dir %q\n' \
    "$SCRIPT_DIR/run.sh" "$CONTAINER_NAME" "$PORT" "$STATE_DIR"
}

require_existing_container() {
  require_docker
  docker container inspect "$CONTAINER_NAME" >/dev/null 2>&1 || die "container '$CONTAINER_NAME' does not exist"
}

case "$COMMAND" in
  start)
    start_container
    ;;
  stop)
    require_existing_container
    docker stop "$CONTAINER_NAME"
    ;;
  status)
    require_existing_container
    docker container inspect --format 'name={{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} image={{.Config.Image}}' "$CONTAINER_NAME"
    ;;
  logs)
    require_existing_container
    exec docker logs --tail 200 "$CONTAINER_NAME"
    ;;
  url)
    require_existing_container
    validate_port
    DEPLOY_DIR="$(existing_directory "$DEPLOY_DIR" "deployment")"
    resolve_node_bin
    exec "$NODE_BIN" "$DEPLOY_DIR/verify.mjs" \
      --url-only \
      --container "$CONTAINER_NAME" \
      --public-url "$PUBLIC_URL"
    ;;
  verify)
    require_existing_container
    validate_port
    DEPLOY_DIR="$(existing_directory "$DEPLOY_DIR" "deployment")"
    STATE_DIR="$(existing_directory "$STATE_DIR" "state directory")"
    resolve_node_bin
    exec "$NODE_BIN" "$DEPLOY_DIR/verify.mjs" \
      --container "$CONTAINER_NAME" \
      --port "$PORT" \
      --public-url "$PUBLIC_URL" \
      --state-dir "$STATE_DIR"
    ;;
esac
