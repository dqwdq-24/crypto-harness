#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
DSH_ROOT="${DSH_HOME:-$HOME/.dsh}"
DEST_ROOT="${DSH_SKILLS_DIR:-$DSH_ROOT/skills}"
DEST_DIR="$DEST_ROOT/symmetric-cryptography-security-skill"

if [[ "${1:-}" == "--help" ]]; then
  cat <<'EOF'
Usage: install-dsh.sh [--force]

Installs this skill into ${DSH_SKILLS_DIR:-$HOME/.dsh/skills} for DeepSeek Harness.
Set DSH_HOME or DSH_SKILLS_DIR to override the destination.
EOF
  exit 0
fi

if [[ "${1:-}" != "" && "${1:-}" != "--force" ]]; then
  echo "unknown option: $1" >&2
  exit 2
fi
if [[ "$DEST_DIR" == "$SOURCE_DIR" || "$DEST_DIR" == "$SOURCE_DIR"/* ]]; then
  echo "destination must not be the source package or one of its children" >&2
  exit 2
fi
if [[ -e "$DEST_DIR" && "${1:-}" != "--force" ]]; then
  echo "destination exists; rerun with --force to replace: $DEST_DIR" >&2
  exit 2
fi

mkdir -p "$DEST_ROOT"
rm -rf "$DEST_DIR"
cp -a "$SOURCE_DIR" "$DEST_DIR"
test -s "$DEST_DIR/SKILL.md"
printf 'Installed DeepSeek Harness skill: %s\n' "$DEST_DIR"
