# Ultron - API Reference

## Base URL

```
http://127.0.0.1:8000/api/v1
```

## Health Check

```
GET /health
```

### Response

```json
{
  "status": "healthy",
  "service": "ultron-backend",
  "version": "1.0.0"
}
```

## Platform Capabilities

```
GET /capabilities
```

### Response

```json
{
  "supported_formats": [".edf", ".edf+", ".bdf", ".csv"],
  "analysis_modules": ["signal_quality", "preprocessing", "frequency_analysis", "connectivity", "statistics", "ml_prediction", "anomaly_detection"],
  "ml_models_available": {"sleep_staging": false, "motor_imagery": false, "cognitive_workload": false},
  "max_recording_duration": 3600,
  "max_channels": 256
}
```

## File Upload

```
POST /recordings
Content-Type: multipart/form-data
```

### Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `file` | file | EEG recording file (EDF, EDF+, BDF, CSV) |
| `session_id` | string | Session identifier (defaults to "default") |

### Response

```json
{
  "recording_id": 1,
  "metadata": { ... },
  "message": "Recording uploaded and parsed successfully",
  "channels_available": 8,
  "sampling_frequency": 256.0,
  "recording_duration": 30.0
}
```

## Get Recording Metadata

```
GET /recordings/{recording_id}
```

### Response

Recording metadata JSON object.

## Delete Recording

```
DELETE /recordings/{recording_id}
```

### Response

```json
{
  "status": "deleted",
  "recording_id": 1,
  "message": "Recording removed successfully"
}
```

## Preprocessing

```
POST /recordings/{recording_id}/preprocess
```

### Request

```json
{
  "steps": [
    {"step_type": "highpass", "parameters": {"lowcut": 1.0}},
    {"step_type": "notch", "parameters": {"frequency": 50.0}},
    {"step_type": "lowpass", "parameters": {"highcut": 40.0}}
  ]
}
```

### Response

```json
{
  "recording_id": 1,
  "status": "preprocessed",
  "n_channels": 8,
  "n_samples": 7680,
  "sampling_rate": 256.0,
  "message": "Preprocessing applied successfully",
  "applied_steps": ["highpass", "notch", "lowpass"]
}
```

## Analysis

```
POST /analysis/{recording_id}
```

### Request

```json
{
  "analysis_type": "frequency",
  "parameters": {
    "bands": {"delta": [0.5, 4.0], "theta": [4.0, 8.0]}
  }
}
```

### Response

Analysis job state JSON.

## ML Model Prediction

```
POST /models/{model_name}/predict
```

### Request

```json
{
  "recording_id": 1
}
```

### Response (success)

```json
{
  "prediction_available": true,
  "model_name": "sleep_staging",
  "prediction": "Wakefulness",
  "confidence": 0.85,
  "model_info": {"version": "0.1.0"}
}
```

### Response (unavailable)

```json
{
  "prediction_unavailable": true,
  "model_name": "sleep_staging",
  "message": "Prediction unavailable — recording does not meet model requirements.",
  "incompatibility_reasons": ["Sampling rate too low", "Missing required channels"]
}
```

## Report Generation

```
POST /reports/generate
```

### Request

```json
{
  "analysis_id": 1,
  "include_sections": ["frequency", "connectivity", "statistics"]
}
```

### Response

```json
{
  "report_id": "report_1_2024-12-27",
  "format": "json",
  "report_data": { ... },
  "download_url": "/api/reports/download/report_1_2024-12-27"
}
```