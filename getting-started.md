# Ultron — Getting Started

## Prerequisites

- Python 3.10+ (developed on Python 3.13)
- Node.js 18+ and npm (developed on Node 22)
- Optional: a C++14 compiler (MSVC Build Tools, GCC, or Clang) for native acceleration
- Optional: Docker with Compose v2 for container deployment

## 1. Install Python dependencies

From the repository root:

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

pip install -r backend/requirements.txt
```

## 2. (Optional) Build the native C++ kernels

```bash
python native/build_native.py
```

This compiles `native/kernels.cpp` into `native/ultron_native<abi>.pyd` (Windows)
or `.so` (Linux/macOS) using pybind11. The backend loads it automatically if
present; otherwise the NumPy fallback in `backend/app/core/native.py` is used.
Check with `GET /api/v1/health` → `native_engine.backend`.

On Windows with Visual Studio Build Tools, `build_native.py` calls `vcvars64.bat`
and `cl.exe`; MinGW/GCC 6.x is too old for pybind11 3.x (`<mutex>`), so prefer MSVC.

## 3. Start the backend

```bash
python backend/run_server.py
# or: uvicorn app:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

Verify:

```bash
curl -s http://127.0.0.1:8000/api/v1/health
```

Expected (native backend may instead report `"python-numpy"`):

```json
{
  "status": "healthy",
  "service": "ultron-backend",
  "version": "1.0.0",
  "native_engine": {"available": true, "backend": "cpp-pybind11"},
  "store": {"active_sessions": 0, "recordings": 0, "analyses": 0}
}
```

## 4. Start the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The Next.js server rewrites `/api/v1/*` to
`ULTRON_API_URL` (default `http://127.0.0.1:8000`). Override it if the backend
runs elsewhere, then rebuild (`npm run build`) because rewrites are baked at build time.

Production mode:

```bash
cd frontend
npm run build
npm run start
```

## 5. Generate a test recording

```bash
python benchmarks/generate_samples.py
```

Writes `data/samples/synthetic_10_20.edf` and `.csv` — clearly labelled synthetic
waveforms with 10 Hz alpha, 6 Hz theta, 21 Hz beta, 50 Hz line noise, blink-like
frontal transients, and 4 event markers. Upload either file in the web UI to try
the full pipeline.

## Docker

```bash
docker compose -f docker/docker-compose.yml up --build
```

The frontend container builds with `ULTRON_API_URL=http://backend:8000`; the
backend container runs `uvicorn` on port 8000. Session temp files live in the
container's ephemeral filesystem unless you mount a volume.

## Configuration

Backend environment variables (see `backend/app/core/config.py`):

| Variable | Default | Meaning |
|----------|---------|---------|
| `ULTRON_HOST`, `ULTRON_PORT` | `127.0.0.1`, `8000` | Bind address |
| `ULTRON_TEMP_DIR` | `backend/temp` | Temporary session `.npy` storage |
| `ULTRON_DATA_DIR` | `data` | Root for sample data and model bundles |
| `ULTRON_MODELS_DIR` | `data/models` | Installed model bundles |
| `ULTRON_MAX_UPLOAD_MB` | `250` | Upload size limit |
| `ULTRON_MAX_DURATION_SEC` | `3600` | Max recording duration |
| `ULTRON_MAX_CHANNELS` | `256` | Max channel count |
| `ULTRON_MAX_TOTAL_SAMPLES` | `60000000` | Max channels × samples |
| `ULTRON_SESSION_TIMEOUT_MIN` | `240` | Session expiry (minutes) |
| `ULTRON_CORS_ORIGINS` | localhost:3000,3001 | Allowed CORS origins |

## Verification

```bash
python -m pytest -q                    # 20 numerical / API tests
python benchmarks/benchmark_native.py  # native vs NumPy equivalence + timing
python -m compileall -q backend/app
cd frontend && npm run build
```
