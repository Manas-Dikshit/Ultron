"""Ultron - Brain Signal Intelligence Platform - Startup Script"""

import uvicorn
import sys
import os

def main():
    """Start the Ultron FastAPI backend server."""
    # Add backend to path
    sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
    
    from backend.app import app
    
    # Configuration from environment
    host = os.getenv("ULTRON_HOST", "127.0.0.1")
    port = int(os.getenv("ULTRON_PORT", "8000"))
    debug = os.getenv("ULTRON_DEBUG", "true").lower() == "true"
    
    print("=" * 60)
    print("Ultron - Brain Signal Intelligence Platform")
    print("=" * 60)
    print(f"Server: http://{host}:{port}")
    print(f"API Docs: http://{host}:{port}/api/v1/docs")
    print(f"Health:   http://{host}:{port}/api/v1/health")
    print(f"Capabilities: http://{host}:{port}/api/v1/capabilities")
    print("=" * 60)
    print("Supported EEG formats: EDF, EDF+, BDF, CSV")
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