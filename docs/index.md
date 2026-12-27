# Ultron Documentation

- [Getting started](../getting-started.md) — installation, native build, Docker, configuration
- [API reference](../api-reference.md) — every `/api/v1` endpoint with real response shapes
- [Scientific foundations](../scientific-foundations.md) — evidence types, quality rules, methods
- [Architecture & analysis details](architecture.md) — module layout, data flow, limitations
- [Privacy & session management](../privacy.md) — local storage and cleanup
- [Current status & roadmap](../development-roadmap.md) — implemented features and remaining work
- [README](../README.md) — overview and quick start

Verification tools:

- `python -m pytest -q` — 20 numerical and end-to-end API tests
- `python benchmarks/benchmark_native.py` — C++ vs NumPy kernel equivalence and timing
- `python benchmarks/generate_samples.py` — synthetic EDF+/CSV test recordings
