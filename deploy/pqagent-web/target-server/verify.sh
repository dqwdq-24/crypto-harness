#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  cat <<'EOF'
Usage: verify.sh

Read the current launch token without printing it, exchange it with Host and
Origin https://chat.cryptollm.net, create one verification session under
/srv/pqagent/state, assert all 12 PQAgent skills, and check the generated model
and cryptanalysis tool configuration.
EOF
  exit 0
fi
[[ $# -eq 0 ]] || die "verify.sh accepts no arguments; run --help"

validate_port
validate_container_name
require_docker
require_running_container
require_installed_runtime
exec "$INSTALLED_NODE" "$INSTALLED_VERIFY" \
  --container "$CONTAINER_NAME" \
  --port "$PORT" \
  --public-url "$PUBLIC_URL" \
  --state-dir "$STATE_DIR"
