# Ultron — Current Status & Roadmap

This document reflects what is **implemented and verified** in this repository,
plus clearly separated remaining work. It does not list unimplemented features
as completed.

## Implemented

### Ingestion & validation
- EDF, EDF+, BDF via pyedflib (with MNE fallback); EDF+ annotations parsed
- CSV with configurable delimiter, header, units, time column, event column,
  channel selection, decimal separator, and honest disclosure of imputed values
- FIF, BrainVision (`.vhdr`/`.eeg`/`.vmrk`), EEGLAB (`.set`/`.fdt`), MAT, GDF,
  and ZIP bundles via MNE-Python
- Unit conversion to µV, numerical/limit validation, session isolation, temporary
  `.npy` persistence, identifying header fields discarded

### Signal quality & preprocessing
- Transparent penalty score with explicit per-flag rules; suspected artifacts
- 15 non-destructive preprocessing steps with provenance history and reset
- FastICA component computation for explicit exclusion

### Analysis engines
- `overview`, `quality`, `frequency`, `time_frequency`, `connectivity`,
  `statistics`, `topography`, `events`, `erp`, `anomalies`, `microstates`,
  `pac`, `compare`, `all`
- Job manager with real progress and cooperative cancellation
- Evidence-typed findings with `UNAVAILABLE` reasons when inputs are insufficient

### Native acceleration
- Six C++14/pybind11 kernels with NumPy fallback, verified equivalence and
  benchmarks

### ML infrastructure
- Three documented model specifications with strict compatibility gating
- Feature extraction and subject-disjoint GroupKFold / held-out training pipeline
- **No trained model bundles are shipped**; `/predict` honestly reports unavailable

### Frontend, reporting, deployment
- Next.js 15 / React / TypeScript / Tailwind / Plotly workspace wired to real API
- JSON, PDF, and CSV reports; windowed signal and analysis exports
- Docker Compose setup, pinned `backend/requirements.txt`
- 20 pytest cases covering numerical equivalence, ingestion, analysis,
  preprocessing, reporting, and model gating

## Remaining work

- Train and evaluate real model bundles on licensed, labelled datasets and
  install them under `data/models/<model_id>/` with `evaluation.json`
- Register additional MNE-supported formats explicitly in the upload UI
  (currently supported by the backend via MNE)
- Automated browser visual regression testing (Playwright/Cypress)
- Extended real-public-dataset comparison against MNE reference pipelines
- Optional GPU/CUDA kernels only if profiling shows a bottleneck (no GPU path
  is claimed today)

## Development commands

```bash
python -m pytest -q
python -m compileall -q backend/app
python benchmarks/benchmark_native.py
python benchmarks/generate_samples.py
(cd frontend && npm run build)
```
