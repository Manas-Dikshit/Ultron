# Ultron - Scientific Foundations

## Evidence Categorization System

Every result in Ultron belongs to one of these categories:

### MEASURED
Directly obtained from the recording.
- **Sampling frequency**
- **Recording duration**
- **Channel count**
- **Signal amplitude values**

### COMPUTED
Mathematically derived results.
- **Alpha power**, **theta power**, **beta power**, **gamma power**
- **Spectral entropy**, **spectral centroid**, **spectral bandwidth**
- **Coherence**, **PLV** (Phase-Locking Value)
- **Hjorth parameters** (activity, mobility, complexity)
- **RMS**, **peak-to-peak**, **zero-crossing rate**

### PREDICTED
Outputs from a validated statistical or ML model.
- **Sleep stage classification** (W, N1, N2, N3, REM)
- **Motor imagery class** (left hand, right hand, tongue)
- **Task-related workload estimation**

### HYPOTHESIS
Potential interpretations requiring additional evidence.
- *"Increased alpha power may indicate relaxed state with eyes closed"*
- *"Elevated beta activity may suggest motor preparation or alertness"*

### UNAVAILABLE
Results that cannot be computed because of missing data, incompatible inputs, or insufficient evidence.

### Evidence Category Assignment

Each finding includes:
- Finding title
- Value
- Units
- Evidence category
- Method used
- Input channels
- Time interval
- Parameters
- Quality limitations
- Confidence or uncertainty when applicable

## Core Architecture

### Modular Monolith

Ultron implements a **modular monolith** architecture — a single application with separated concerns.

**No microservices, no Kubernetes, no Kafka, no Redis, and no external database.**

```
Raw EEG Recording
        |
        v
File Validation & Metadata Extraction
        |
        v
Signal Quality Assessment
        |
        v
Preprocessing Pipeline
        |
        v
Python Scientific Engine (NumPy, SciPy, MNE-Python)
        |
        +------------------------+
        |                        |
        v                        v
C++ Native Engine       Scientific ML Engine
        |                        |
        +-----------+------------+
                    |
                    v
          Analysis Result Builder
                    |
                    v
          FastAPI Layer
                    |
                    v
          Next.js Visualization
                    |
                    v
          Reports & Data Exports
```

### Key Design Principles

| Principle | Description |
|-----------|-------------|
| **Inspect before implementing** | Existing code inspected; reuse over creation |
| **Reuse before creating** | Existing components connected; no redundant implementations |
| **Do not over-engineer** | Modular monolith; simplest architecture that works |
| **No fake functionality** | No hardcoded results, no random metrics, no placeholder charts |
| **Evidence-based** | Results categorized as MEASURED/COMPUTED/PREDICTED/HYPOTHESIS/UNAVAILABLE |
| **Privacy-first** | No permanent database, no external telemetry, offline-first |
| **No medical claims** | Research platform only; no diagnoses or medical conclusions |

### Scientific Validation

#### Unit Tests
- File parsing, unit conversion, filtering, FFT
- FFT, PSD, band-power calculation
- Entropy, connectivity, statistical features
- Native C++ function correctness

#### Synthetic Test Signals
- Known-frequency sine waves
- Mixed-frequency signals
- White noise
- Signals with 50 Hz interference
- Flat channels
- Signals with injected artifacts

**Permitted for testing but never presented as real human recordings.**

#### Numerical Validation
- Expected spectral peaks verification
- Correct frequency-band power
- Correct amplitude units
- Python versus C++ agreement
- Filter behavior verification
- Correct missing data handling
- Reproducibility with documented tolerances

#### Real-Data Validation
- End-to-end analysis on actual public EEG recordings
- Comparison with established tools (MNE-Python)
- Documented discrepancies and limitations

## Privacy and Session Management

Ultron is privacy-first:

- **No permanent database** — recordings stored temporarily only
- **No external telemetry** — no data sent to third parties
- **No automatic uploading** — recordings never sent to cloud services
- **No external AI API requirement** — all processing local
- **Random session identifiers** — no persistent user IDs
- **Temporary recording storage** — auto-cleanup after expiration
- **Session isolation** — recordings isolated per session
- **Configurable session expiration** — user-set timeout
- **Manual delete recording action** — explicit removal
- **Clear all session data action** — remove everything

**Temporary files removed after:**
- Expiration of session timeout
- Explicit deletion by user
- Application shutdown

The application runs entirely offline after dependencies and models are installed.

## Development Roadmap

Ultron is built incrementally across 36 phases:

| Phase | Focus |
|-------|-------|
| 1 | Repository audit and foundation ✓ |
| 2 | Core recording pipeline |
| 3 | Scientific analysis |
| 4 | Advanced neuroscience modules |
| 5 | Native acceleration (C++ kernels) |
| 6 | Machine learning pipeline |
| 7 | Production hardening |
| 8-12 | Expanded analysis modules |
| 13-18 | Native C++ integration |
| 19-24 | ML model library |
| 25-28 | Enhanced visualization |
| 29-32 | Docker & deployment |
| 33-36 | Production hardening & scaling |

Each phase maintains a fully functioning application. The project is structured for incremental development where each phase builds upon the previous while maintaining a fully functioning application.

No core functionality is mocked; all results originate from actual computations on real or synthetic data.