# Ultron — Architecture & Analysis Details

## Module layout

```
backend/app/
  __init__.py          FastAPI app, health/capabilities, canonical slash middleware
  core/
    config.py          limits, environment variables, 10-20 coordinates, bands
    types.py           Pydantic schemas (metadata, steps, findings, quality)
    store.py           Session/Recording/JobManager, memmap .npy lifecycle
    http.py            session resolution, 404 helpers
    native.py          pybind11 loader + NumPy reference fallback
  ingestion/
    readers.py         EDF/BDF/CSV/MNE parsers, unit conversion, annotations
    router.py          upload, inspect-csv, signal views, exports, events
  preprocessing/
    engine.py          ordered non-destructive step pipeline
    router.py          apply/reset/status/ICA endpoints
  analysis/
    engine.py          job dispatch, windowing, overview, `all`
    quality.py         penalty-rule quality assessment
    spectral.py        Welch PSD, band power, STFT/CWT
    connectivity.py    Pearson/coherence/PLV/PLI/wPLI/iCoh + graph metrics
    statistics.py      time-domain, spectral and entropy features
    advanced.py        anomalies, microstates, PAC, topography
    events.py          event timeline, ERP epochs
    evidence.py        evidence-typed finding construction
    router.py          async analysis jobs, status, cancel, export
  models/
    registry.py        model specs, compatibility gating, bundle loading
    features.py        per-epoch feature extraction
    training.py        subject-disjoint training/evaluation pipeline
    router.py          list/predict/train/uninstall
  reporting/
    router.py          JSON/PDF/CSV report generation
native/
  kernels.cpp          C++14 pybind11 kernels
  build_native.py      local compiler discovery and build
frontend/
  lib/api.ts           typed API client with X-Session-Id handling
  app/page.tsx         upload/configuration landing page
  app/workspace/page.tsx  analysis workspace with Plotly visualizations
  next.config.js       /api/v1 rewrite to ULTRON_API_URL
benchmarks/
  benchmark_native.py  equivalence + timing
  generate_samples.py  clearly labelled synthetic EDF+/CSV generator
tests/                 pytest numerical and API verification
docker/                backend/frontend Dockerfiles, docker-compose.yml
```

## Data flow

1. **Upload** (`POST /recordings/`): files staged inside the session directory;
   parsed into canonical µV `(channels, samples)`; identifying header fields
   dropped; validated against limits; saved as float32 `<recording_id>.npy`;
   originals deleted; `compute_overview` seeds quality and spectral findings.
2. **Preprocess** (optional): `PreprocessingEngine` starts from
   `rec.raw_data()`, applies each validated step to a new array, persists
   `<recording_id>_processed.npy`, clears the results cache, and records full
   provenance. `raw_data()` is never mutated.
3. **Analyze** (`POST /analysis/`): `JobManager` executes the requested engine
   on a cooperative worker, updating `progress`/`stage` so the UI can poll
   `/analysis/{id}/status` and cancel cleanly.
4. **Findings** (`GET /analysis/findings/{recording_id}`): derived from the
   actual computed results and metadata, each tagged with its evidence type.
5. **Report** (`POST /reports/`): serializes metadata, quality, preprocessing
   history, findings, and selected results into JSON, PDF, or CSV.

## Proxy and slash handling

Next.js rewrites `/api/v1/:path*` to `${ULTRON_API_URL}/api/v1/:path*` with
`skipTrailingSlashRedirect: true`. Some FastAPI routes declare a trailing
slash; `_CanonicalSlashMiddleware` in `backend/app/__init__.py` matches the
incoming path against canonical OpenAPI paths and rewrites the ASGI scope path
internally, with `app.router.redirect_slashes = False`. This prevents 307
redirects from leaking the internal backend hostname or dropping POST bodies.

## Scientific limitations

- **Volume conduction:** Pearson correlation, coherence, and phase measures
  cannot distinguish true connectivity from common source/projection. wPLI and
  imaginary coherence reduce zero-lag volume-conduction contamination but do
  not eliminate it.
- **Topography:** scalp maps are inverse-distance-weighted interpolations from
  >=3 verified electrode coordinates, not source-localized cortical estimates.
  Channel names not in the fixed 10-20/10-10 table get no coordinates.
- **Filter edges:** zero-phase Butterworth (`sosfiltfilt`) introduces boundary
  transients, especially with low high-pass cutoffs; interpret the first and
  last ~1 s cautiously.
- **Artifacts:** without EOG/EMG/ECG reference channels, suspected ocular or
  muscular artifacts cannot be confirmed from scalp EEG alone.
- **ERP/ERSP/PAC:** require event markers; PAC uses time-shifted surrogates and
  is sensitive to non-stationarity and signal-to-noise ratio.
- **ML:** no trained bundles are included. A bundle is only usable after
  subject-disjoint evaluation documented in `evaluation.json`; incompatible
  recordings always return `prediction_unavailable: true`.
- **No clinical inference:** all outputs are numerical measurements or
  computations on the uploaded signal; no diagnoses or medical advice.

## Verification

```bash
python -m pytest -q                    # analytic & API tests
python benchmarks/benchmark_native.py  # C++ / NumPy equivalence and timing
python -m compileall -q backend/app
cd frontend && npm run build
```
