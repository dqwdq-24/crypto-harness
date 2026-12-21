#!/usr/bin/env bash

# Shared, non-secret target-server settings for start/stop/status/verify.

TARGET_SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
APP_ROOT="${PQAGENT_APP_ROOT:-/opt/crypto-harness}"
DATA_ROOT="${PQAGENT_DATA_ROOT:-/srv/pqagent}"
CONTAINER_NAME="${PQAGENT_CONTAINER_NAME:-crypto-harness-web}"
IMAGE="${PQAGENT_IMAGE:-pqagent-security:2026.10.20-web-r2}"
PORT="${PORT:-18090}"
PUBLIC_URL="${PQAGENT_PUBLIC_URL:-https://chat.cryptollm.net/}"
TRUSTED_HOSTS="${PQAGENT_TRUSTED_HOSTS:-chat.cryptollm.net,pqagent.cryptollm.net,8.137.78.198,10.144.144.3,192.168.3.19,172.17.0.1,localhost,127.0.0.1}"
CONFIG_DIR="$DATA_ROOT/config"
STATE_DIR="$DATA_ROOT/state"
INPUT_DIR="$DATA_ROOT/workspace/input"
RESULTS_DIR="$DATA_ROOT/workspace/results"
INSTALLED_VERIFY="$APP_ROOT/deploy/pqagent-web/verify.mjs"
INSTALLED_NODE="$APP_ROOT/bin/node"

die() {
  printf 'pqagent-target: %s\n' "$*" >&2
  exit 1
}

require_command() {
  command -v "$1" >/dev/null 2>&1 || die "required command is unavailable: $1"
}

validate_port() {
  [[ "$PORT" =~ ^[0-9]{1,5}$ ]] && (( 10#$PORT >= 1 && 10#$PORT <= 65535 )) ||
    die "PORT must be an integer from 1 to 65535"
  PORT="$((10#$PORT))"
}

require_docker() {
  require_command docker
  docker info >/dev/null 2>&1 || die "Docker daemon is unavailable"
}

validate_container_name() {
  [[ "$CONTAINER_NAME" =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]] ||
    die "PQAGENT_CONTAINER_NAME is not a valid Docker container name"
}

container_exists() {
  docker container inspect "$CONTAINER_NAME" >/dev/null 2>&1
}

require_container() {
  container_exists || die "container '$CONTAINER_NAME' does not exist"
}

container_is_running() {
  [[ "$(docker container inspect --format '{{.State.Running}}' "$CONTAINER_NAME")" == true ]]
}

require_running_container() {
  require_container
  container_is_running || die "container '$CONTAINER_NAME' is not running"
}

require_installed_runtime() {
  [[ -x "$INSTALLED_NODE" ]] || die "installed Node runtime is missing: $INSTALLED_NODE"
  [[ -f "$APP_ROOT/deploy/pqagent-web/entrypoint.mjs" ]] ||
    die "installed entrypoint is missing under $APP_ROOT"
  [[ -f "$INSTALLED_VERIFY" ]] || die "installed verifier is missing: $INSTALLED_VERIFY"
  [[ -f "$CONFIG_DIR/model.json" ]] || die "model configuration is missing: $CONFIG_DIR/model.json"
  [[ -d "$STATE_DIR" ]] || die "state directory is missing: $STATE_DIR"
  [[ -d "$INPUT_DIR" ]] || die "input directory is missing: $INPUT_DIR"
  [[ -d "$RESULTS_DIR" ]] || die "results directory is missing: $RESULTS_DIR"
  "$INSTALLED_NODE" --version 2>/dev/null | grep -Eq '^v24\.' ||
    die "installed runtime is not Node 24"
}
