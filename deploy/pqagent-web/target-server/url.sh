#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  cat <<'EOF'
Usage: url.sh

Print the current tokenized public login URL. The URL is a credential and its
redirection may be kept by shell history or logs. Use it only in a trusted
terminal and do not paste it into tickets, chat, monitoring, or documentation.
EOF
  exit 0
fi
[[ $# -eq 0 ]] || die "url.sh accepts no arguments; run --help"

validate_port
validate_container_name
require_docker
require_running_container
require_installed_runtime
printf 'pqagent-target: WARNING: the following URL grants login access; treat it as a credential\n' >&2
exec "$INSTALLED_NODE" "$INSTALLED_VERIFY" \
  --url-only \
  --container "$CONTAINER_NAME" \
  --public-url "$PUBLIC_URL"
