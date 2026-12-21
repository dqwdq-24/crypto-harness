#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  cat <<'EOF'
Usage: start.sh

Create and start crypto-harness-web from the imported target tree. Settings
come from PQAGENT_APP_ROOT, PQAGENT_DATA_ROOT, PQAGENT_CONTAINER_NAME,
PQAGENT_IMAGE, PORT, PQAGENT_PUBLIC_URL, and PQAGENT_TRUSTED_HOSTS.

The command refuses a running or unmanaged container with the same name. It
never changes nginx, DNS, frp, or another container and never reads api-key
into the host environment or command line.
EOF
  exit 0
fi
[[ $# -eq 0 ]] || die "start.sh accepts no arguments; run --help"

validate_port
validate_container_name
require_docker
require_installed_runtime
[[ -x "$APP_ROOT/native/system/packages/linux-x64/bin/landlock-run" ]] ||
  die "installed landlock-run is missing under $APP_ROOT"
[[ "$PUBLIC_URL" == https://* ]] || die "PQAGENT_PUBLIC_URL must use HTTPS"
[[ "$TRUSTED_HOSTS" != *$'\n'* && "$TRUSTED_HOSTS" != *$'\r'* ]] ||
  die "PQAGENT_TRUSTED_HOSTS must not contain newlines"

image_platform="$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$IMAGE" 2>/dev/null)" ||
  die "Docker image '$IMAGE' is not loaded; run import-bundle.sh first"
[[ "$image_platform" == linux/amd64 ]] ||
  die "image '$IMAGE' has platform $image_platform; expected linux/amd64"

if container_exists; then
  managed="$(docker container inspect --format '{{index .Config.Labels "pqagent-web.target-managed"}}' "$CONTAINER_NAME")"
  status="$(docker container inspect --format '{{.State.Status}}' "$CONTAINER_NAME")"
  if container_is_running || [[ "$managed" != true || "$status" != exited ]]; then
    die "container '$CONTAINER_NAME' already exists and is running or unmanaged; inspect it manually"
  fi
  docker rm "$CONTAINER_NAME" >/dev/null
fi

container_id="$(docker run \
  --detach \
  --name "$CONTAINER_NAME" \
  --init \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --shm-size 2g \
  --add-host host.docker.internal:host-gateway \
  --restart unless-stopped \
  --publish "127.0.0.1:${PORT}:${PORT}" \
  --label pqagent-web.target-managed=true \
  --volume "$APP_ROOT:/opt/crypto-harness:ro" \
  --volume "$CONFIG_DIR:/config:ro" \
  --volume "$STATE_DIR:/state:rw" \
  --volume "$INPUT_DIR:/workspace/input:ro" \
  --volume "$RESULTS_DIR:/workspace/results:rw" \
  --entrypoint /opt/crypto-harness/bin/node \
  --env PQAGENT_REPO=/opt/crypto-harness \
  --env PQAGENT_NODE_BIN=/opt/crypto-harness/bin/node \
  --env PQAGENT_MODEL_CONFIG=/config/model.json \
  --env PQAGENT_API_KEY_FILE=/config/api-key \
  --env PQAGENT_STATE_DIR=/state \
  --env PQAGENT_WORKSPACE=/workspace/results \
  --env "PQAGENT_SERVE_PORT=${PORT}" \
  --env "PQAGENT_PUBLIC_URL=${PUBLIC_URL}" \
  --env "PQAGENT_TRUSTED_HOSTS=${TRUSTED_HOSTS}" \
  --env PQAGENT_PROMPT_FILE=/opt/crypto-harness/deploy/pqagent-web/prompt.txt \
  --env PQAGENT_SKILLS_ASSET_DIR=/opt/crypto-harness/packages/cryptanalysis/skill-cryptanalysis/assets \
  --env PYTHONDONTWRITEBYTECODE=1 \
  "$IMAGE" \
  /opt/crypto-harness/deploy/pqagent-web/entrypoint.mjs)"

printf 'pqagent-target: started %s (%.12s) on 127.0.0.1:%s\n' \
  "$CONTAINER_NAME" "$container_id" "$PORT"
printf 'pqagent-target: next: %s/status.sh && %s/verify.sh\n' "$SCRIPT_DIR" "$SCRIPT_DIR"
