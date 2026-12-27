"""Start the Ultron FastAPI backend server."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import uvicorn

# Ensure the repository root is importable whether launched from the repo root,
# from backend/, or from an installed package context.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main() -> None:
    host = os.getenv("ULTRON_HOST", "127.0.0.1")
    port = int(os.getenv("ULTRON_PORT", "8000"))
    debug = os.getenv("ULTRON_DEBUG", "false").lower() == "true"

    print("=" * 60)
    print("Ultron - Brain Signal Intelligence Platform")
    print("=" * 60)
    print(f"Server:       http://{host}:{port}")
    print(f"API Docs:     http://{host}:{port}/api/v1/docs")
    print(f"Health:       http://{host}:{port}/api/v1/health")
    print(f"Capabilities: http://{host}:{port}/api/v1/capabilities")
    print("=" * 60)
    print("Primary formats: EDF, EDF+, BDF, CSV (plus FIF/BrainVision/SET/MAT/GDF)")
    print("Press Ctrl+C to stop the server")
    print()

    uvicorn.run(
        "backend.app:app",
        host=host,
        port=port,
        reload=debug,
        access_log=debug,
    )


if __name__ == "__main__":
    main()
