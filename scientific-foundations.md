# Ultron — Scientific Foundations

## Evidence categorization

Every result in Ultron belongs to exactly one evidence category:

| Category | Meaning | Examples |
|----------|---------|----------|
| `MEASURED` | Read directly from file headers or configuration | Sampling frequency, duration, channel count, units, event onsets |
| `COMPUTED` | Deterministic mathematical transform of the signal | Welch PSD, band power, entropy, correlation, coherence, Hjorth parameters |
| `PREDICTED` | Output of a locally installed, evaluated ML model | Only produced when a validated bundle meets all compatibility requirements |
| `HYPOTHESIS` | Interpretation requiring independent confirmation | Rarely emitted; always stated as tentative, never as diagnosis |
| `UNAVAILABLE` | Cannot be computed from available inputs | ERP without event markers, topography without electrode coordinates, uninstalled model |

Each finding records: `title`, `value`, `units`, `evidence`, `method`,
`input_channels`, `time_interval`, `parameters`, `quality_limitations`,
`confidence_or_uncertainty`, `visualization`, and `reason` (for `UNAVAILABLE`).

## Canonical signal representation

- All ingested signals are converted to **µV** using file header physical units
  or explicit CSV `units`.
- Internal arrays are shaped `(channels, samples)` and stored as float32
  memory-mapped `.npy` files in a per-session temporary directory.
- EDF/BDF personally identifying header fields (patient name, recording ID,
  birthdate) are discarded at ingestion.
- Every channel carries an optional normalized 10-20/10-10 spherical coordinate
  from a fixed table. Unknown channel names get `position_source: "none"`;
  coordinates are **never guessed** from channel count.

## Signal quality rule (transparent, not a black-box percentage)

`overall_score = max(0, 100 − 15×critical_flags − 5×warning_flags − 1×min(suspected_artifact_seconds, 20))`

Categories: `good ≥ 80`, `fair 50–79`, `poor < 50`. The exact arithmetic is
returned in `quality.score_rule`. Each flag includes its numeric threshold in
`rule`, e.g.:

- `flat_channel` (critical): `std < max(0.05, 1e-4 × median_rms) µV` or
  peak-to-peak `< 2 ×` that limit
- `saturated_channel` (critical): `>20%` of samples within 1% of the amplitude
  rail and `std < 1 µV`
- `abnormal_amplitude` (critical): `RMS > 500 µV` or peak-to-peak `> 2500 µV`
- `disconnected_indicator`, `noisy_channel`, `baseline_drift`,
  `high_frequency_contamination`, `power_line_interference` (warning)
- `low_channel_consistency` (warning): median pairwise EEG correlation `< 0.05`

Detected artifacts are marked **suspected** unless a dedicated EOG/EMG/ECG
reference channel confirms the physiological source. Scalp EEG alone cannot
unambiguously classify artifact origin.

## Analysis methods

- **Frequency:** Welch PSD (`scipy.signal.welch`, scaling `"psd"`, µV²/Hz),
  trapezoidal integration over delta (0.5–4), theta (4–8), alpha (8–13),
  beta (13–30), gamma (30–100) Hz; absolute and relative band power; bands above
  Nyquist are reported as unsupported rather than silently dropped.
- **Time-frequency:** Short-time Fourier transform (Hann window) or complex
  Morlet continuous wavelet transform; optional event-related spectral
  perturbation (ERSP) when markers exist.
- **Connectivity:** Pearson correlation, magnitude-squared coherence, PLV, PLI,
  wPLI, and imaginary coherence, plus graph metrics (density, modularity /
  communities, degree). Zero-lag volume conduction is a known limitation of
  amplitude/phase similarity measures.
- **Statistics:** RMS, variance, skewness, kurtosis, Hjorth activity/mobility/
  complexity, permutation entropy (Bandt–Pompe), sample entropy
  (Richman–Moorman, `m=2`, `r=0.2×std`), Higuchi fractal dimension, DFA alpha,
  Hurst exponent, zero-crossing rate, autocorrelation.
- **Topography:** inverse-distance-weighted interpolation from verified 3D
  electrode coordinates projected onto the scalp plane; requires ≥3 known
  positions.
- **ERP:** event-aligned epochs with baseline correction and amplitude-rejection
  thresholds; returns `available: false` with an explicit reason when no events
  are present.
- **Anomalies / microstates / PAC / compare:** robust z-score windows,
  global-field-potential clustering, Hilbert phase-amplitude modulation index
  with time-shifted surrogates, and permutation-based interval/channel
  comparisons.

## Native acceleration

The optional C++14 pybind11 extension implements six numerically equivalent
kernels: `rolling_rms`, `column_means`, `band_power_trapezoid`,
`correlation_matrix`, `sample_entropy`, `permutation_entropy`. They are wired
into hot paths (band power, correlation matrices, entropy). Both implementations
are checked for numerical equivalence in `tests/test_native.py` and timed in
`benchmarks/benchmark_native.py`. Speedups vary by kernel and input size; NumPy
vectorization is competitive for some shapes, so no blanket speedup is claimed.

## Validation philosophy

- Analytic test signals with known spectra and correlations verify numerical
  correctness (e.g. a 10 Hz sine recovers a 10 Hz PSD peak and Parseval variance).
- Filter tests verify attenuation of out-of-band and line components while
  preserving in-band signal.
- Python vs C++ equivalence is asserted within `1e-9` absolute/relative
  tolerance.
- Synthetic sample files (`benchmarks/generate_samples.py`) are used for testing
  and demos only, never presented as real human EEG.
- No clinical diagnosis, neurological conclusion, or unverified cognitive
  inference is produced.

See [docs/architecture.md](docs/architecture.md) for pipeline details and
[development-roadmap.md](development-roadmap.md) for verified current status.
