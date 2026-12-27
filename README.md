# Ultron

**Decode the electrical language of the brain.**

Ultron is a local-first, research-grade computational neuroscience platform for
analyzing real EEG recordings. Upload EDF/EDF+/BDF/CSV (and formats supported by
MNE-Python), inspect the signal, run reproducible signal-processing and spectral
analyses, visualize computed results, and export evidence-typed reports.

**Not a medical diagnostic device.** Ultron computes numerical quantities from
the signal you provide; it does not diagnose neurological conditions.

## Stack

| Layer | Technology |
|-------|------------|
| Frontend | Next.js 15, React, TypeScript, Tailwind CSS, Plotly.js |
| Backend | FastAPI, Pydantic, NumPy, SciPy, MNE-Python, scikit-learn, PyWavelets, ReportLab |
| Acceleration | Optional C++14/pybind11 extension (`native/kernels.cpp`), with NumPy fallback |
| Storage | In-memory session state + float32 memory-mapped temporary `.npy` files; **no database** |

## Quick start

Requirements: Python 3.10+ and Node.js 18+.

```bash
# Backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt
python backend/run_server.py            # http://127.0.0.1:8000

# Frontend (second terminal)
cd frontend && npm install && npm run dev   # http://localhost:3000
```

The frontend rewrites `/api/v1/*` to `ULTRON_API_URL` (default
`http://127.0.0.1:8000`). For production: `cd frontend && npm run build && npm run start`.

**Optional native acceleration:** `python native/build_native.py` compiles
`native/ultron_native<abi>.pyd/.so` with MSVC, GCC, or Clang. `GET /api/v1/health`
reports `native_engine.backend` as `cpp-pybind11` or `python-numpy`.

**Docker:** `docker compose -f docker/docker-compose.yml up --build`

## Try it with a synthetic sample

```bash
python benchmarks/generate_samples.py    # writes data/samples/synthetic_*.edf/.csv
```

These are explicitly **synthetic test waveforms** (known sinusoids, line noise,
blink-like transients, Gaussian noise) — not human recordings.

## What it actually does

- **Ingestion:** EDF, EDF+, BDF, CSV and MNE-readable formats (FIF, BrainVision,
  EEGLAB SET, MAT, GDF). Converts channel units to canonical µV, discards
  personally identifying EDF header fields, validates limits and numerical
  validity, parses EDF+ annotations / CSV event columns.
- **Quality assessment:** transparent penalty rule
  `100 − 15×critical − 5×warning − 1×artifact_seconds (capped at 20)` with every
  flag carrying its explicit threshold. Artifacts are labelled *suspected* unless
  confirmed by dedicated EOG/EMG/ECG reference channels.
- **Non-destructive preprocessing:** 15 step types (filtering, notch, resampling,
  re-referencing, ICA exclusion, artifact rejection, channel selection, baseline
  correction) applied to a separate processed array with full provenance history;
  reset restores the raw signal.
- **Analyses:** `overview`, `quality`, `frequency`, `time_frequency`,
  `connectivity`, `statistics`, `topography`, `events`, `erp`, `anomalies`,
  `microstates`, `pac`, `compare`, `all`.
- **Evidence-typed findings:** every finding is `MEASURED`, `COMPUTED`,
  `PREDICTED`, `HYPOTHESIS`, or `UNAVAILABLE`, with method, channels, parameters,
  and quality limitations. Unavailable analyses report *why*, never placeholder data.
- **ML models:** three model *specifications* (`sleep_staging`, `motor_imagery`,
  `cognitive_workload`) with strict compatibility gating and a subject-disjoint
  training/evaluation pipeline. **No trained bundles are shipped**: predictions
  return `prediction_unavailable: true` until a locally trained, evaluated bundle
  is installed in `data/models/<model_id>/`.
- **Reports & exports:** JSON, PDF, CSV reports, windowed raw/processed signal
  CSV/JSON export, and analysis result export.

## API overview

All endpoints use prefix `/api/v1`. Uploads and recording-scoped requests carry
the `X-Session-Id` header returned at upload.

```bash
curl -s http://127.0.0.1:8000/api/v1/health
curl -s http://127.0.0.1:8000/api/v1/capabilities
curl -X POST http://127.0.0.1:8000/api/v1/recordings/ \
  -F "files=@data/samples/synthetic_10_20.edf"
# => {"session_id": "...", "recording": {"recording_id": "...", ...}, ...}

curl -X POST http://127.0.0.1:8000/api/v1/analysis/ \
  -H "X-Session-Id: <session_id>" -H "Content-Type: application/json" \
  -d '{"recording_id":"<recording_id>","analysis_type":"all"}'
```

See [api-reference.md](api-reference.md) for complete endpoints and payloads.

## Verification

```bash
python -m compileall -q backend/app
python -m pytest -q
python benchmarks/benchmark_native.py
(cd frontend && npm run build)
```

## Documentation

- [Getting started](getting-started.md) — installation on Windows/Linux/macOS, Docker, native build
- [API reference](api-reference.md) — endpoints, headers, real response shapes
- [Scientific foundations](scientific-foundations.md) — methods, evidence types, quality rules
- [Architecture & analysis details](docs/architecture.md) — pipeline, modules, limitations
- [Privacy & session lifecycle](privacy.md) — local storage, cleanup, identifying headers
- [Current status & roadmap](development-roadmap.md) — implemented vs remaining work
