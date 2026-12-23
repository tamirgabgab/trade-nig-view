#!/usr/bin/env bash
# mktree.sh <name> [commit]: a worktree for one lane, with a node_modules of its own that links to the main one's packages
# (its own .tmp and .vite, so two lanes' typecheck and vitest caches never meet).
set -euo pipefail
name=$1; commit=${2:-HEAD}
root=/home/user/trade-nig-view
tree=/tmp/claude-0/s/485016263033/scratchpad/trees/$name
mkdir -p "$(dirname "$tree")"
git -C "$root" worktree add --detach "$tree" "$commit" >/dev/null
mkdir "$tree/frontend/node_modules"
find "$root/frontend/node_modules" -mindepth 1 -maxdepth 1 ! -name .tmp ! -name .vite ! -name .vite-temp ! -name .vitest-cache \
  -exec ln -s {} "$tree/frontend/node_modules/" \;
mkdir -p "$tree/frontend/node_modules/.tmp"
echo "$tree at $(git -C "$tree" rev-parse --short HEAD)"
