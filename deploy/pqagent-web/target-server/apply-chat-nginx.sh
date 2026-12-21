#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
NGINX_CONFIG="${PQAGENT_NGINX_CONFIG:-/etc/nginx/conf.d/chat.cryptollm.net.conf}"
NGINX_BACKUP_ROOT="${PQAGENT_NGINX_BACKUP_ROOT:-/root/pqagent-backups}"
NGINX_BIN="${PQAGENT_NGINX_BIN:-nginx}"
TEMPLATE="${PQAGENT_NGINX_TEMPLATE:-$SCRIPT_DIR/chat.cryptollm.net.conf}"
PAUSE_CHAT=false
CONFIRM_PAUSE=false
TEST_MODE=false
CHAT_CONTAINER="new_webui"

die() {
  printf 'pqagent-nginx: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Usage: apply-chat-nginx.sh [--pause-chat --confirm-pause-chat] [--test-mode]

Back up the current chat.cryptollm.net nginx configuration, install the PQAgent
reverse proxy, validate it with nginx -t, and reload nginx only after validation.
Any validation, replacement, or reload failure restores the backup.

By default this script changes nginx only and stops no container. Pausing the
old chat requires both --pause-chat and --confirm-pause-chat. Only new_webui is
eligible; no other container is stopped.

Environment overrides used by that operation:
  PQAGENT_NGINX_CONFIG       default /etc/nginx/conf.d/chat.cryptollm.net.conf
  PQAGENT_NGINX_BACKUP_ROOT  default /root/pqagent-backups
  PQAGENT_NGINX_BIN          default nginx
  PQAGENT_NGINX_TEMPLATE     default chat.cryptollm.net.conf beside this script

--test-mode is for automated tests. It requires non-system config, backup, and
nginx paths and disables container actions.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --pause-chat) PAUSE_CHAT=true; shift ;;
    --confirm-pause-chat) CONFIRM_PAUSE=true; shift ;;
    --test-mode) TEST_MODE=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown option '$1'; run --help" ;;
  esac
done

if [[ "$PAUSE_CHAT" == true && "$CONFIRM_PAUSE" != true ]]; then
  die "--pause-chat also requires --confirm-pause-chat"
fi
if [[ "$PAUSE_CHAT" != true && "$CONFIRM_PAUSE" == true ]]; then
  die "--confirm-pause-chat requires --pause-chat"
fi
if [[ "$TEST_MODE" == true ]]; then
  normalized_config="$(realpath -m -- "$NGINX_CONFIG")"
  normalized_backup_root="$(realpath -m -- "$NGINX_BACKUP_ROOT")"
  [[ "$normalized_config" == /tmp/* || "$normalized_config" == /var/tmp/* ]] ||
    die "--test-mode requires PQAGENT_NGINX_CONFIG below /tmp or /var/tmp"
  [[ "$normalized_backup_root" == /tmp/* || "$normalized_backup_root" == /var/tmp/* ]] ||
    die "--test-mode requires PQAGENT_NGINX_BACKUP_ROOT below /tmp or /var/tmp"
  [[ "$PAUSE_CHAT" == false ]] || die "--test-mode refuses container actions"
else
  [[ "$(id -u)" -eq 0 ]] || die "run as root or with sudo"
fi

[[ -f "$NGINX_CONFIG" && ! -L "$NGINX_CONFIG" ]] ||
  die "existing nginx configuration is missing or is a symlink: $NGINX_CONFIG"
[[ -f "$TEMPLATE" && ! -L "$TEMPLATE" ]] ||
  die "nginx template is missing: $TEMPLATE"
command -v "$NGINX_BIN" >/dev/null 2>&1 || die "nginx executable is unavailable: $NGINX_BIN"

umask 077
mkdir -p -- "$NGINX_BACKUP_ROOT"
NGINX_BACKUP_ROOT="$(cd -- "$NGINX_BACKUP_ROOT" && pwd -P)"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup="$NGINX_BACKUP_ROOT/chat.cryptollm.net.conf.$timestamp.bak"
counter=1
while [[ -e "$backup" || -L "$backup" ]]; do
  backup="$NGINX_BACKUP_ROOT/chat.cryptollm.net.conf.$timestamp-$(printf '%03d' "$counter").bak"
  counter=$((counter + 1))
done
cp --preserve=mode,timestamps -- "$NGINX_CONFIG" "$backup"
chmod 0600 -- "$backup"

config_dir="$(dirname -- "$NGINX_CONFIG")"
staged_config="$(mktemp "$config_dir/.chat.cryptollm.net.apply.XXXXXX")"
recovery="$config_dir/.chat.cryptollm.net.recovery.$$"
installed=false
paused_chat=false
old_chat_was_running=false
cleanup() {
  rm -f -- "$staged_config"
  if [[ "$installed" == false && -e "$recovery" ]]; then rm -f -- "$recovery"; fi
}
trap cleanup EXIT

cp -- "$TEMPLATE" "$staged_config"
chmod 0644 -- "$staged_config"
cp --preserve=mode,timestamps -- "$NGINX_CONFIG" "$recovery"
mv -- "$staged_config" "$NGINX_CONFIG"
installed=true

restore_after_failure() {
  printf 'pqagent-nginx: applying the new configuration failed; restoring backup %s\n' "$backup" >&2
  cp --preserve=mode,timestamps -- "$recovery" "$NGINX_CONFIG"
  rm -f -- "$recovery"
  "$NGINX_BIN" -t >/dev/null 2>&1 || true
  if [[ "$paused_chat" == true && "$old_chat_was_running" == true && "$TEST_MODE" == false ]]; then
    docker start "$CHAT_CONTAINER" >/dev/null 2>&1 || true
  fi
  exit 1
}

if ! "$NGINX_BIN" -t; then
  restore_after_failure
fi

if [[ "$PAUSE_CHAT" == true ]]; then
  if ! command -v docker >/dev/null 2>&1; then
    printf 'pqagent-nginx: docker is unavailable for --pause-chat\n' >&2
    restore_after_failure
  fi
  if ! docker container inspect "$CHAT_CONTAINER" >/dev/null 2>&1; then
    printf "pqagent-nginx: container '%s' does not exist\n" "$CHAT_CONTAINER" >&2
    restore_after_failure
  fi
  old_chat_status="$(docker container inspect --format '{{.State.Running}}' "$CHAT_CONTAINER")" || {
    printf "pqagent-nginx: cannot inspect container '%s'\n" "$CHAT_CONTAINER" >&2
    restore_after_failure
  }
  if [[ "$old_chat_status" == true ]]; then
    old_chat_was_running=true
    docker stop "$CHAT_CONTAINER" >/dev/null || {
      printf 'pqagent-nginx: could not pause %s\n' "$CHAT_CONTAINER" >&2
      restore_after_failure
    }
    paused_chat=true
  fi
fi

if ! "$NGINX_BIN" -s reload; then
  restore_after_failure
fi
rm -f -- "$recovery"
installed=false

printf 'pqagent-nginx: reloaded with %s\n' "$NGINX_CONFIG"
printf 'pqagent-nginx: previous configuration: %s\n' "$backup"
if [[ "$PAUSE_CHAT" == true ]]; then
  if [[ "$paused_chat" == true ]]; then
    printf 'pqagent-nginx: paused %s\n' "$CHAT_CONTAINER"
  else
    printf 'pqagent-nginx: %s was already stopped\n' "$CHAT_CONTAINER"
  fi
else
  printf 'pqagent-nginx: no container was stopped\n'
fi
