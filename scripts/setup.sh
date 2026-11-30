#!/usr/bin/env bash
# Install backend (uv) and frontend (npm) dependencies and create .env if missing.
. "$(dirname "$0")/_common.sh"
require uv "Install: curl -LsSf https://astral.sh/uv/install.sh | sh"
require node "Install Node.js 22 LTS or newer."
[ -f "$REPO_ROOT/.env" ] || { cp "$REPO_ROOT/.env.example" "$REPO_ROOT/.env"; echo "Created .env"; }
step "Backend: uv sync";  (cd "$BACKEND_DIR" && uv sync)
save_installed "$BACKEND_DIR" .venv "${BACKEND_LOCKS[@]}"
step "Frontend: npm ci";  (cd "$FRONTEND_DIR" && npm ci)
save_installed "$FRONTEND_DIR" node_modules "${FRONTEND_LOCKS[@]}"
echo "Setup complete. Next: ./scripts/dev.sh"
