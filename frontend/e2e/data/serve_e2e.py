"""The E2E backend on two ports, as ``app.serve`` opens them: the computer's, and after it the
phone's (PH1). Chromium takes ``phone.localhost`` for this computer and for a safe address, so the
phone's cookie works as over the private network's HTTPS."""

import os
from pathlib import Path

import uvicorn
from app.serve import bind

if __name__ == "__main__":  # a long run's processes import this file again
    mine = int(os.environ["E2E_BACKEND_PORT"])
    folder = Path(os.environ["CHARTLAB_DATA_DIR"]) / "phone"
    folder.mkdir()
    (folder / "address.txt").write_text("phone.localhost", "utf-8")
    os.environ["CHARTLAB_PHONE_PORT"] = str(mine + 1)
    sockets = [bind("127.0.0.1", port) for port in (mine, mine + 1)]
    uvicorn.Server(uvicorn.Config("app.main:create_app", factory=True)).run(sockets=sockets)
