#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  printf 'Usage: stop.sh\n\nStop %s and preserve its bind-mounted state. No container is removed.\n' "$CONTAINER_NAME"
  exit 0
fi
[[ $# -eq 0 ]] || die "stop.sh accepts no arguments; run --help"

validate_container_name
require_docker
require_container
docker stop "$CONTAINER_NAME" >/dev/null
printf 'pqagent-target: stopped %s; state and results were preserved\n' "$CONTAINER_NAME"
