#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  printf 'Usage: status.sh\n\nPrint non-secret Docker state for %s.\n' "$CONTAINER_NAME"
  exit 0
fi
[[ $# -eq 0 ]] || die "status.sh accepts no arguments; run --help"

validate_container_name
require_docker
require_container
docker container inspect \
  --format 'name={{.Name}} status={{.State.Status}} running={{.State.Running}} exit={{.State.ExitCode}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} image={{.Config.Image}}' \
  "$CONTAINER_NAME"
