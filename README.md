# Ultron

**Decode the electrical language of the brain.**

A research-grade computational neuroscience platform for EEG signal analysis.

## Quick Start

```bash
# Backend
cd backend && uvicorn app:app --host 127.0.0.1 --port 8000

# Frontend  
cd frontend && npm run dev
```

## Supported Formats

- EDF, EDF+, BDF, CSV

## API

- `GET /api/v1/health` - Health check
- `GET /api/v1/capabilities` - Platform capabilities
- `POST /api/v1/recordings` - Upload EEG file
- `GET /api/v1/analysis/{id}` - Get analysis results
- `POST /api/v1/models/{name}/predict` - ML predictions

## Philosophy

- Evidence-based: MEASURED/COMPUTED/PREDICTED/HYPOTHESIS/UNAVAILABLE
- Privacy-first: no database, offline-first
- No fake functionality, no medical claims

## Repository

https://github.com/your-org/ultron