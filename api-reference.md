# Ultron — API Reference

Base URL: `http://127.0.0.1:8000/api/v1` (or via the Next.js frontend at
`http://localhost:3000/api/v1`).

All recording-scoped endpoints require the `X-Session-Id` header returned by
`POST /recordings/`. Identifiers are strings, not integers. Interactive OpenAPI
docs are available at `http://127.0.0.1:8000/docs`.

Trailing slashes are normalized internally without HTTP redirects, so POST
bodies are preserved through the Next.js proxy.

## Health, capabilities, session

### `GET /health`

```json
{
  "status": "healthy",
  "service": "ultron-backend",
  "version": "1.0.0",
  "native_engine": {
    "available": true,
    "backend": "cpp-pybind11",
    "functions": ["rolling_rms", "column_means", "band_power_trapezoid",
                  "correlation_matrix", "sample_entropy", "permutation_entropy"]
  },
  "store": {"active_sessions": 0, "recordings": 0, "analyses": 0,
            "oldest_session_age_sec": 0.0}
}
```

`native_engine.backend` is `"python-numpy"` when the optional C++ extension is
not installed.

### `GET /capabilities`

Returns `version`, `supported_formats`, `primary_formats`, `analysis_modules`,
`frequency_bands_hz`, `ml_models` (specifications with availability and
validation metrics), `native_engine`, `limits`, and `privacy`.

### `GET /session` (`X-Session-Id`)

Returns session ID, `timeout_minutes`, and store counts.

## Recordings

### `POST /recordings/`

Upload one or more files (`files`, multipart). Supports EDF, EDF+, BDF, CSV,
FIF, BrainVision (`.vhdr` + `.eeg` + `.vmrk`), EEGLAB (`.set` + `.fdt`), MAT,
GDF, and ZIP bundles. Optional form field `csv_config` is a JSON string:

| Key | Default | Meaning |
|-----|---------|---------|
| `sampling_rate` | `null` | Required unless a valid `time_column` is present |
| `units` | `"uV"` | Source units: `V`, `mV`, `µV`/`uV`, `nV` |
| `time_column` | `null` | Column name containing seconds |
| `channel_columns` | `null` | Explicit channel column names (default: all non-time/event columns) |
| `event_column` | `null` | Column containing event labels |
| `delimiter` | `","` | CSV delimiter |
| `has_header` | `true` | Whether first row is a header |
| `skip_rows` | `0` | Rows to skip before data |
| `decimal` | `"."` | Decimal separator (`.` or `,`) |

Response:

```json
{
  "session_id": "5503f2b99817",
  "recording": {
    "recording_id": "8f2b6f657f88",
    "file_origin": "synthetic_10_20.edf",
    "file_format": "EDF+",
    "session_id": "5503f2b99817",
    "sampling_frequency": 256.0,
    "recording_duration": 60.0,
    "n_channels": 8,
    "n_samples": 15360,
    "channels": [{"name": "Fp1", "units": "µV", "original_units": "uV",
                  "position": [-0.30, 0.78, 0.54], "position_source": "standard_10_20",
                  "is_good": true}],
    "events": [{"onset": 5.0, "duration": 0.1, "description": "stim_01", "sample": 1280}],
    "event_count": 4,
    "warnings": [],
    "units": "µV"
  },
  "message": "Recording uploaded, validated and assessed successfully"
}
```

Invalid files, unsupported extensions, channels with no valid numeric samples,
and missing sampling rates return HTTP 400. Partially missing CSV values are
imputed with 0 µV **and** disclosed in `warnings`.

### `POST /recordings/inspect-csv`

Form fields `file`, `delimiter` (default `,`), `has_header` (default `true`).
Returns headers, preview rows, `inferred_time_column`,
`suggested_channel_columns`, and `suggested_config` for configuring upload.

### `GET /recordings/`, `DELETE /recordings/`

List recordings or clear all recordings in the session.

### `GET /recordings/{recording_id}`, `DELETE /recordings/{recording_id}`

Metadata, or explicit deletion (removes temporary `.npy` files).

### `GET /recordings/{recording_id}/metadata`, `/channels`, `/quality`, `/events`

Subsets of the recording state: metadata, channel info (including electrode
coordinates when known), the quality assessment, and the event timeline.

### `POST /recordings/{recording_id}/events/import`

Import event markers onto an existing recording.

### `GET /recordings/{recording_id}/signal`

Query params: `start`, `duration`, `channels` (comma-separated),
`processed` (`true`/`false`, default `true`), `max_points` (bucketed
downsampling preserving peaks). Returns `sampling_rate`, `start_sec`, `end_sec`,
and `series[channel] = {times, values, min, max}` in µV.

### `GET /recordings/{recording_id}/export/signal`

Query params: `start`, `duration`, `channels`, `processed`, `format` (`csv` or
`json`). CSV columns begin with `time_s` followed by channel names.

## Preprocessing

### `POST /recordings/{recording_id}/preprocess`

Body: `{"steps": [...], "preserve_original": true}`. Steps are applied in order
to a separate processed array; the raw array is never modified. Step types:

`dc_removal`, `detrend`, `highpass` (`lowcut`, `order`), `lowpass` (`highcut`,
`order`), `bandpass` (`lowcut`, `highcut`, `order`), `notch` (`frequency`,
`bandwidth`, `order`), `resample` (`new_sampling_rate`), `channel_selection`
(`channels`), `bad_channel_exclusion` (`channels`), `average_reference`,
`reference_channel` (`channels`), `baseline_correction` (`baseline`),
`ica_exclusion` (`components`), `artifact_rejection` (`threshold_uv`).

Response includes `status`, `applied_steps`, `excluded_channels`,
`rejected_segments`, `processing_history` (parameters, shapes, software
versions), and `before_summary`/`after_summary`.

### `GET /recordings/{recording_id}/preprocess`

Returns `preprocessed`, `processing_history`, current/raw sampling rates and
channel lists.

### `POST /recordings/{recording_id}/preprocess/reset`

Deletes the processed memmap and restores the raw signal.

### `POST /recordings/{recording_id}/preprocess/ica`

Optional `n_components` query param (2–40). Computes FastICA components for
inspection before explicit exclusion.

## Analysis

### `POST /analysis/`

Body: `{"recording_id": "...", "analysis_type": "...", "parameters": {},
"channels": null, "time_window": null}`. Returns a job object:

```json
{"analysis_id": "6875e01565f3", "recording_id": "8f2b6f657f88",
 "analysis_type": "frequency", "status": "running", "progress": 0.0}
```

Supported `analysis_type` values (also listed by `/capabilities`):

| Type | Key parameters | Notes |
|------|----------------|-------|
| `overview` | — | Quality + spectral summary, run automatically on upload |
| `quality` | — | Transparent penalty rule + artifact timeline |
| `frequency` | `channels`, `time_window`, `bands`, `nperseg`, `time_varying` | Welch PSD, absolute/relative band power |
| `time_frequency` | `channel`, `method` (`stft`/`cwt`), `f_min`, `f_max`, `nperseg`, `ersp` | STFT or Morlet CWT heatmap |
| `connectivity` | `method` (`pearson`, `coherence`, `plv`, `pli`, `wpli`, `imaginary_coherence`), `band_hz`, `threshold`, `channels` | Matrix + graph metrics |
| `statistics` | `channels`, `complexity`, `time_window` | Time-domain, spectral and entropy features |
| `topography` | `bands`, `time_window` | IDW scalp maps; `UNAVAILABLE` if <3 known electrode positions |
| `events` | — | Event counts and labels |
| `erp` | `t_pre`, `t_post`, `baseline`, `event_label`, `channels`, `rejection_threshold_uv` | `available: false` with reason when no markers |
| `anomalies` | `window_sec`, `z_threshold`, `channels` | Robust z-score windows |
| `microstates` | `n_states`, `time_window` | GFP-based clustering |
| `pac` | `channel`, `phase_band_hz`, `amp_band_hz`, `n_surrogates` | Hilbert modulation index + surrogates |
| `compare` | `mode` (`intervals`/`channels`), `intervals` or `channel_a`/`channel_b`, `window_sec`, `alpha`, `n_permutations` | Window-level comparisons |
| `all` | — | Runs quality, frequency, connectivity, statistics, anomalies, ERP (if events), events, topography |

### `GET /analysis/{analysis_id}/status`, `GET /analysis/{analysis_id}`

Job state with `status` (`queued`/`running`/`completed`/`failed`/`cancelled`),
`progress`, `stage`, `error`, `duration_sec`. Poll status until terminal.

### `GET /analysis/{analysis_id}/results`

Computed result dictionary keyed by analysis module.

### `POST /analysis/{analysis_id}/cancel`

Cooperative cancellation of queued/running work.

### `GET /analysis/{analysis_id}/export?format=json|csv`

Exports the analysis result dictionary as JSON or flattened CSV.

### `GET /analysis/findings/{recording_id}`

Returns `{"findings": [...], "evidence_legend": {...}}`. Each finding carries
`title`, `value`, `units`, `evidence` (`MEASURED`, `COMPUTED`, `PREDICTED`,
`HYPOTHESIS`, `UNAVAILABLE`), `method`, `input_channels`, `time_interval`,
`parameters`, `quality_limitations`, `confidence_or_uncertainty`,
`visualization`, and `reason`.

## Machine learning models

### `GET /models/`, `GET /models/{model_id}`

Specifications for `sleep_staging`, `motor_imagery`, and `cognitive_workload`,
each including required channels, sampling rate, minimum duration, required
preprocessing, feature definition, `available`, `validation_metrics`, and
`limitations`.

### `POST /models/{model_id}/predict?recording_id=...`

Runs strict compatibility checks before loading any installed bundle. With no
trained bundle installed:

```json
{
  "model_name": "Motor Imagery (feature-based classifier)",
  "model_version": "0.1.0",
  "prediction_unavailable": true,
  "message": "Prediction unavailable — recording does not meet model requirements.",
  "incompatibility_reasons": ["No trained and evaluated model is installed (capability not installed)"],
  "model_info": { "...": "..." }
}
```

Predictions are **never fabricated**: `prediction` is absent when unavailable.

### `POST /models/{model_id}/train`

Trains from a labelled dataset using subject-disjoint GroupKFold / held-out
evaluation. Requires `metadata.json`, `evaluation.json`, and `model.joblib` in
`data/models/<model_id>/` for the model to become available.

### `DELETE /models/{model_id}`

Uninstalls a model bundle.

## Reports

### `POST /reports/?recording_id=...&format=json|pdf|csv`

Builds a reproducible report from actual recorded results and findings.
`format=json` returns:

```json
{
  "report_id": "...", "generated_at": "...", "ultron_version": "1.0.0",
  "sections_selected": [...],
  "disclaimer": "Ultron is a research signal-analysis platform, not a medical diagnostic device. ...",
  "metadata": {...}, "quality_assessment": {...},
  "preprocessing_history": [...], "findings": [...],
  "frequency": {...}, "models": {...}, "limitations": [...]
}
```

`format=pdf` returns a ReportLab PDF (`application/pdf`), `format=csv` returns
an evidence table with header `evidence,title,value,units,method,reason`.

### `GET /reports/{report_id}`, `GET /reports/{report_id}/download`

Retrieve or download a generated report.
