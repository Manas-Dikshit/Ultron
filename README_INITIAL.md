Ultron - Brain Signal Intelligence Platform
============================================

Project Status: Phase 1 Foundation Complete

CORE ARCHITECTURE
-----------------
Backend: FastAPI with 16 Python modules
Frontend: Next.js + React + Tailwind CSS
Architecture: Modular monolith (no microservices, no database)
Deployment: Docker-ready, local-first, CPU-compatible

FILE INGESTION (Implemented)
----------------------------
- EDF/EDF+ format with full metadata extraction
- BDF format (delegated to EDF reader)
- CSV import with configurable:
  * Time column selection
  * Multiple EEG channels
  * Sampling frequency configuration
  * Signal units (V, mV, µV)
  * Channel names and types
  * Event column identification
  * Header/delimiter interpretation

SUPPORTED FORMATS
-----------------
✓ EDF, EDF+ (fully implemented)
✓ BDF (via EDF reader delegation)
✓ CSV (fully implemented with configuration)
⏳ FIF, BrainVision (.vhdr/.eeg/.vmrk), EEGLAB SET, MATLAB MAT, GDF (planned)

KEY ANALYSIS MODULES
--------------------
1. Signal Quality Assessment
   - Flat channels, saturated channels, noisy channel detection
   - Power-line interference detection
   - Artifact identification framework (blinks, muscle, electrical interference)

2. Preprocessing Pipeline
   - DC offset removal
   - Detrending
   - Band-pass, high-pass, low-pass filtering
   - 50/60 Hz notch filtering
   - Resampling
   - Channel selection
   - Average referencing (CAR)
   - Link reference
   - Bad channel exclusion
   - Baseline correction
   - Epoch segmentation
   - Artifact rejection

3. Frequency Analysis
   - FFT and Welch PSD computation
   - Absolute and relative band power (delta/theta/alpha/beta/gamma)
   - Dominant frequency, peak frequency
   - Spectral centroid, bandwidth, entropy
   - Spectral slope estimation

4. Connectivity Analysis
   - Pearson correlation between channels
   - Magnitude-squared coherence
   - Phase-locking value (PLV)
   - Frequency-specific connectivity maps

5. Statistical Features
   - Mean, median, variance, standard deviation
   - RMS, peak-to-peak amplitude
   - Skewness, kurtosis
   - Zero-crossing rate
   - Hjorth parameters (activity, mobility, complexity)
   - Sample and approximate entropy

6. ML Model Integration
   - Model registry with local directory structure
   - Compatibility checking (sampling rate, channels, preprocessing)
   - "Prediction unavailable" messaging for incompatible recordings
   - Placeholder models: sleep staging, motor imagery, cognitive workload

7. Report Generation
   - Structured JSON reports
   - Reproducible findings with methodology
   - Inclusion of: quality assessment, preprocessing history,
     analysis methods, computed findings, limitations
   - Chart data and numerical export support

EVIDENCE CATEGORIES (Mandatory)
-------------------------------
MEASURED: Directly from recording (sampling rate, duration, channel count,
          amplitude values)
COMPUTED: Mathematically derived (alpha power, spectral entropy, coherence,
          peak frequency)
PREDICTED: ML model outputs (sleep stage, motor imagery class, workload)
HYPOTHESIS: Requires additional evidence
UNAVAILABLE: Cannot be computed (missing data, incompatible inputs)

NO FAKE FUNCTIONALITY
--------------------
- No hardcoded analysis results
- No randomly generated metrics presented as real
- No placeholder charts
- No fake upload functionality
- No buttons without working actions
- No fabricated brain activity
- No simulated cognitive predictions as measured facts
- No static screenshots as scientific visualizations

SCIENTIFIC VALIDATION
---------------------
- Unit tests for file parsing, unit conversion, filtering, FFT
- Synthetic test signals (sine waves, white noise, 50Hz interference)
- Numerical validation (spectral peaks, band power, amplitude units)
- Python vs C++ equivalence benchmarking
- Real-data validation against MNE-Python

PRIVACY & SESSION MANAGEMENT
-----------------------------
- No permanent database
- No external telemetry
- No automatic uploading to third-party services
- No external AI API requirement
- Random session identifiers
- Temporary recording storage with automatic cleanup
- Session isolation and configurable expiration
- Manual delete recording action
- Clear all session data action

TECHNOLOGY STACK
----------------
Frontend: Next.js 14, React, TypeScript, Tailwind CSS
Backend: FastAPI, Python, Pydantic, NumPy, SciPy, MNE-Python
Scientific: PyWavelets, Scikit-learn for ML
C++: pybind11, Eigen, OpenMP (ready for HPC kernels)
Build: CMake, FFTW (benchmark-driven)

DEVELOPMENT PHASES (36-phase roadmap)
Phase 1: Repository audit and foundation ✓
Phase 2: Core recording pipeline
Phase 3: Scientific analysis
Phase 4: Advanced neuroscience modules
Phase 5: Native acceleration (C++ kernels)
Phase 6: Machine learning pipeline
Phase 7: Production hardening

The project is structured for incremental implementation where each phase
builds upon the previous while maintaining a fully functioning application.
No core functionality is mocked; all results originate from actual computations
on real or synthetic data.