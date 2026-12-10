#!/usr/bin/env bash
# Copy ChartLab's Claude skills (.claude/skills/chartlab-*, DT15) to ~/.claude/skills, so
# /chartlab-plan, /chartlab-check and the others work in Claude Code from any folder. Replaces only
# the chartlab-* folders there; run it again after an update. --remove deletes them instead.
. "$(dirname "$0")/_common.sh"
target="$HOME/.claude/skills"

rm -rf "$target"/chartlab-*
if [ "${1:-}" = "--remove" ]; then
  echo "Removed the ChartLab skills from $target."
  exit 0
fi

mkdir -p "$target"
copied=0
for dir in "$REPO_ROOT"/.claude/skills/chartlab-*/; do
  cp -R "${dir%/}" "$target/" # no trailing slash: BSD cp would copy the folder's contents
  copied=$((copied + 1))
done
find "$target" -path "$target/chartlab-*" -name __pycache__ -type d -prune -exec rm -rf {} +
echo "Copied $copied folders to $target (the skills and their shared helper)."
echo "In Claude Code, type /chartlab- to see them. ChartLab must be running for them to answer."
