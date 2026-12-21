#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
NGINX_CONFIG="${PQAGENT_NGINX_CONFIG:-/etc/nginx/conf.d/chat.cryptollm.net.conf}"
NGINX_BACKUP_ROOT="${PQAGENT_NGINX_BACKUP_ROOT:-/root/pqagent-backups}"
NGINX_BIN="${PQAGENT_NGINX_BIN:-nginx}"
SELECTED_BACKUP=""
START_CHAT=false
STOP_NEW=false
REMOVE_NEW=false
TEST_MODE=false
CHAT_CONTAINER="new_webui"
NEW_CONTAINER="crypto-harness-web"

die() {
  printf 'pqagent-rollback: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Usage: rollback.sh [--backup PATH] [container options]

Restore the selected (or latest UTC timestamped) nginx backup, test it, and
reload nginx. The current configuration is restored if validation or reload
fails. No container is changed unless its explicit option is present.

Container options:
  --start-chat   start old new_webui after nginx rollback succeeds
  --stop-new     stop crypto-harness-web
  --remove-new   remove crypto-harness-web; requires it to be stopped already

  --backup PATH  select a backup below PQAGENT_NGINX_BACKUP_ROOT
  --test-mode    automated tests only, with non-system paths and no Docker actions

Container options are intentionally separate: rollback never assumes permission
to stop, remove, or start any container. No other container is named or changed.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --backup) [[ $# -ge 2 && -n "$2" ]] || die "--backup requires a value"; SELECTED_BACKUP="$2"; shift 2 ;;
    --start-chat) START_CHAT=true; shift ;;
    --stop-new) STOP_NEW=true; shift ;;
    --remove-new) REMOVE_NEW=true; shift ;;
    --test-mode) TEST_MODE=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown option '$1'; run --help" ;;
  esac
done

if [[ "$TEST_MODE" == true ]]; then
  normalized_config="$(realpath -m -- "$NGINX_CONFIG")"
  normalized_backup_root="$(realpath -m -- "$NGINX_BACKUP_ROOT")"
  [[ "$normalized_config" == /tmp/* || "$normalized_config" == /var/tmp/* ]] ||
    die "--test-mode requires PQAGENT_NGINX_CONFIG below /tmp or /var/tmp"
  [[ "$normalized_backup_root" == /tmp/* || "$normalized_backup_root" == /var/tmp/* ]] ||
    die "--test-mode requires PQAGENT_NGINX_BACKUP_ROOT below /tmp or /var/tmp"
  [[ "$START_CHAT" == false && "$STOP_NEW" == false && "$REMOVE_NEW" == false ]] ||
    die "--test-mode refuses Docker container actions"
else
  [[ "$(id -u)" -eq 0 ]] || die "run as root or with sudo"
fi

[[ -d "$NGINX_BACKUP_ROOT" && ! -L "$NGINX_BACKUP_ROOT" ]] ||
  die "nginx backup root is missing: $NGINX_BACKUP_ROOT"
NGINX_BACKUP_ROOT="$(cd -- "$NGINX_BACKUP_ROOT" && pwd -P)"
if [[ -z "$SELECTED_BACKUP" ]]; then
  SELECTED_BACKUP="$(find "$NGINX_BACKUP_ROOT" -maxdepth 1 -type f -name 'chat.cryptollm.net.conf.*.bak' -print | LC_ALL=C sort | tail -n 1)"
  [[ -n "$SELECTED_BACKUP" ]] || die "no chat.cryptollm.net nginx backup exists under $NGINX_BACKUP_ROOT"
else
  [[ "$SELECTED_BACKUP" == /* ]] || SELECTED_BACKUP="$NGINX_BACKUP_ROOT/$SELECTED_BACKUP"
  [[ -f "$SELECTED_BACKUP" && ! -L "$SELECTED_BACKUP" ]] ||
    die "selected backup is missing or is a symlink: $SELECTED_BACKUP"
  SELECTED_BACKUP="$(realpath -e -- "$SELECTED_BACKUP")"
fi
case "$SELECTED_BACKUP" in
  "$NGINX_BACKUP_ROOT"/chat.cryptollm.net.conf.*.bak) ;;
  *) die "selected backup must be a chat.cryptollm.net.conf.*.bak file directly under $NGINX_BACKUP_ROOT" ;;
esac
[[ -f "$NGINX_CONFIG" && ! -L "$NGINX_CONFIG" ]] ||
  die "current nginx configuration is missing or is a symlink: $NGINX_CONFIG"
command -v "$NGINX_BIN" >/dev/null 2>&1 || die "nginx executable is unavailable: $NGINX_BIN"

config_dir="$(dirname -- "$NGINX_CONFIG")"
recovery="$(mktemp "$config_dir/.chat.cryptollm.net.rollback.XXXXXX")"
cp --preserve=mode,timestamps -- "$NGINX_CONFIG" "$recovery"
restore_current() {
  cp --preserve=mode,timestamps -- "$recovery" "$NGINX_CONFIG"
  "$NGINX_BIN" -t >/dev/null 2>&1 || true
  rm -f -- "$recovery"
}
trap 'rm -f -- "$recovery"' EXIT

cp --preserve=mode,timestamps -- "$SELECTED_BACKUP" "$NGINX_CONFIG"
if ! "$NGINX_BIN" -t; then
  printf 'pqagent-rollback: restored backup failed validation; keeping the previous current configuration\n' >&2
  restore_current
  exit 1
fi
if ! "$NGINX_BIN" -s reload; then
  printf 'pqagent-rollback: nginx reload failed; restoring the previous current configuration\n' >&2
  restore_current
  exit 1
fi
rm -f -- "$recovery"

if [[ "$TEST_MODE" == false && ( "$START_CHAT" == true || "$STOP_NEW" == true || "$REMOVE_NEW" == true ) ]]; then
  command -v docker >/dev/null 2>&1 || die "docker is required for requested container actions"
fi
if [[ "$STOP_NEW" == true ]]; then
  docker container inspect "$NEW_CONTAINER" >/dev/null 2>&1 || die "container '$NEW_CONTAINER' does not exist"
  docker stop "$NEW_CONTAINER" >/dev/null
  printf 'pqagent-rollback: stopped %s\n' "$NEW_CONTAINER"
fi
if [[ "$REMOVE_NEW" == true ]]; then
  docker container inspect "$NEW_CONTAINER" >/dev/null 2>&1 || die "container '$NEW_CONTAINER' does not exist"
  [[ "$(docker container inspect --format '{{.State.Running}}' "$NEW_CONTAINER")" == false ]] ||
    die "container '$NEW_CONTAINER' is still running; use --stop-new before --remove-new"
  docker rm "$NEW_CONTAINER" >/dev/null
  printf 'pqagent-rollback: removed %s\n' "$NEW_CONTAINER"
fi
if [[ "$START_CHAT" == true ]]; then
  docker container inspect "$CHAT_CONTAINER" >/dev/null 2>&1 || die "container '$CHAT_CONTAINER' does not exist"
  docker start "$CHAT_CONTAINER" >/dev/null
  printf 'pqagent-rollback: started %s\n' "$CHAT_CONTAINER"
fi

printf 'pqagent-rollback: nginx restored from %s and reloaded\n' "$SELECTED_BACKUP"
if [[ "$TEST_MODE" == false ]]; then
  printf 'pqagent-rollback: no container was changed unless an explicit option requested it\n'
fi
