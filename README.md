# Ultron - Brain Signal Intelligence Platform

## Overview

Ultron is a fully functional, research-grade computational neuroscience and brain signal intelligence platform. It allows users to upload raw human brain electrical recordings, process them using advanced mathematical algorithms, and extract scientifically defensible insights.

**NOT a typical AI chatbot, dashboard template, hackathon prototype, or visual demonstration.** It is a real, end-to-end functioning scientific application capable of processing actual EEG recordings.

Every displayed result originates from real computations, actual input data, or a properly validated model. Results are never fabricated.

## Architecture

Ultron implements a **modular monolith** architecture — a single application with separated concerns, no microservices, no Kubernetes, no Kafka, no Redis, and no external database.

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

### Core Principles

| Principle | Description |
|-----------|-------------|
| **Inspect before implementing** | Existing code inspected; reuse over creation |
| **Reuse before creating** | Existing components connected; no redundant implementations |
| **Do not over-engineer** | Modular monolith; simplest architecture that works |
| **No fake functionality** | No hardcoded results, no random metrics, no placeholder charts |
| **Evidence-based** | Results categorized as MEASURED/COMPUTED/PREDICTED/HYPOTHESIS/UNAVAILABLE |
| **Privacy-first** | No permanent database, no external telemetry, offline-first |
| **No medical claims** | Research platform only; no diagnoses or medical conclusions |

## Technology Stack

### Frontend
- **Next.js 14** with App Router
- **React 19** with TypeScript
- **Tailwind CSS** with scientific dark color palette
- **Plotly.js** for scientific charts
- **Lucide-react** for icons

### Backend
- **FastAPI** with automatic OpenAPI documentation
- **Python 3.11+**
- **Pydantic** for data validation
- **NumPy** and **SciPy** for numerical computing
- **MNE-Python** for EEG processing
- **SciPy** for signal processing
- **Pybind11** for C++ native extensions (optional)

### High-Performance Computing
- **C++** with pybind11 for computation-critical operations
- **Eigen** library for matrix operations
- **OpenMP** for parallel processing (where appropriate)
- **FFTW** only if benchmarking shows meaningful advantage over optimized SciPy

### Storage
- **No database** (PostgreSQL, MySQL, MongoDB, SQLite)
- In-memory analysis state
- Temporary working directories
- Automatic cleanup
- User-initiated export

### Deployment
- **Docker** and **Docker Compose**
- **Local-first execution**
- **CPU-compatible processing**
- **Optional GPU acceleration** only where genuinely useful

## Supported EEG File Formats

### Primary Formats (Implemented)
- **EDF** (European Data Format) - version 1.0 and 1.0a
- **EDF+** - extended format
- **BDF** (BioSIGNUM Data Format)

### Primary Formats (CSV Import)
- Configurable CSV recordings with:
  - Time column selection
  - Multiple EEG channels
  - Sampling frequency configuration
  - Signal units (V, mV, µV)
  - Channel names and types
  - Optional event markers
  - Header/delimiter configuration

### Additional Formats (via established readers)
- FIF (MNE-Python supported)
- BrainVision (.vhdr, .eeg, .vmrk)
- EEGLAB SET
- MATLAB MAT
- GDF

**Multi-file upload support** for BrainVision bundles and EEGLAB .set with associated .fdt files.

### CSV Import Configuration
```
time,Fp1,Fp2,C3,C4
0.000,12.4,10.2,8.1,9.3
0.004,13.1,10.8,8.5,9.7
0.008,12.8,11.1,8.2,9.1
```

Configurable parameters:
- Sampling rate
- Units: V, mV, µV
- Time column
- Channel columns
- Event columns
- Header interpretation
- Delimiter

## System Requirements

### Minimum
- **OS**: Windows 10/11, macOS 10.15+, Linux (Ubuntu 20.04+)
- **RAM**: 8 GB minimum (16 GB recommended)
- **Storage**: 2 GB free disk space
- **Python**: 3.11+
- **Node.js**: 18+

### Recommended
- **OS**: Windows 11, macOS 13+, Ubuntu 22.04 LTS
- **RAM**: 16 GB+ (32 GB for multi-channel recordings)
- **Storage**: 5 GB free disk space
- **Python**: 3.11+
- **Node.js**: 20+

## Installation

### Local Development (Without Docker)

#### 1. Backend Setup

```bash
# Clone the repository
git clone https://github.com/your-org/ultron.git
cd ultron

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install backend dependencies
pip install -r backend/requirements.txt

# Install the package in development mode
cd backend
pip install -e .

# Start the server
python run_server.py
# or: uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

#### 2. Frontend Setup

```bash
# Install frontend dependencies
cd frontend
npm install

# Start development server
npm run dev
# App runs at http://localhost:3000
```

#### 3. Verify Connection

```
Backend:  http://127.0.0.1:8000
Frontend: http://localhost:3000

Test: http://127.0.0.1:8000/api/v1/health
```

### Docker Deployment

```bash
# Using docker-compose
docker compose up --build

# Or build and run manually
docker build -t ultron-backend ./backend
docker build -t ultron-frontend ./frontend
docker run -p 8000:8000 ultron-backend
docker run -p 3000:3000 ultron-frontend
```

### Windows PowerShell Setup

```powershell
# Backend
cd \Projects\Ultron\backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
uild-server.py

# Frontend
cd \Projects\Ultron\frontend
npm install
npm run dev
```

## API Documentation

### Base URL
```
http://127.0.0.1:8000/api/v1
```

### Health Check
```
GET /health
{
  "status": "healthy",
  "service": "ultron-backend",
  "version": "1.0.0"
}
```

### Platform Capabilities
```
GET /capabilities
{
  "supported_formats": [".edf", ".edf+", ".bdf", ".csv", ...],
  "analysis_modules": ["signal_quality", "preprocessing", "frequency_analysis", ...],
  "ml_models_available": {"sleep_staging": false, ...},
  "max_recording_duration": 3600,
  "max_channels": 256
}
```

### File Upload
```
POST /recordings
Content-Type: multipart/form-data

Parameters:
- file: EEG recording file (EDF, EDF+, BDF, CSV)
- session_id: Session identifier (defaults to "default")

Response:
{
  "recording_id": 1,
  "metadata": { ... },
  "message": "Recording uploaded and parsed successfully",
  "channels_available": 8,
  "sampling_frequency": 256.0,
  "recording_duration": 30.0
}
```

### Get Recording Metadata
```
GET /recordings/{recording_id}
```

### Delete Recording
```
DELETE /recordings/{recording_id}
```

### Preprocessing
```
POST /recordings/{recording_id}/preprocess
{
  "steps": [
    {"step_type": "highpass", "parameters": {"lowcut": 1.0}},
    {"step_type": "notch", "parameters": {"frequency": 50.0}},
    {"step_type": "lowpass", "parameters": {"highcut": 40.0}}
  ]
}
```

### Frequency Analysis
```
POST /analysis
{
  "analysis_type": "frequency",
  "parameters": {
    "bands": {"delta": [0.5, 4.0], "theta": [4.0, 8.0]}
  }
}
```

### ML Model Prediction
```
POST /models/{model_name}/predict
{
  "recording_id": 1
}
```

Returns "prediction unavailable" if recording doesn't meet model requirements.

### Report Generation
```
POST /reports/generate
{
  "analysis_id": 1,
  "include_sections": ["frequency", "connectivity", "statistics"]
}
```

## Evidence-Based Results System

Ultron's most important differentiator is its ability to separate scientific evidence from interpretation. Every result belongs to one of these categories:

### MEASURED
Directly obtained from the recording.
- Sampling frequency
- Recording duration
- Channel count
- Signal amplitude

### COMPUTED
Mathematically derived results.
- Alpha power
- Spectral entropy
- Coherence
- Peak frequency

### PREDICTED
Outputs from a validated statistical or ML model.
- Estimated sleep stage
- Motor imagery class
- Task-related workload classification

### HYPOTHESIS
Potential interpretations requiring additional evidence.

### UNAVAILABLE
Results that cannot be computed because of missing data, incompatible inputs, or insufficient evidence.

**Every finding includes:**
- Finding title
- Value
- Units
- Evidence category
- Method
- Input channels
- Time interval
- Parameters
- Quality limitations
- Confidence or uncertainty when applicable
- Supporting visualization

## Analysis Modules

### 1. Signal Quality Assessment
- Flat channels detection
- Saturated channels detection
- Noisy channel identification
- Power-line interference (50/60 Hz)
- Abnormal amplitude flags
- Excessive missing samples
- Artifact identification (blinks, muscle, electrical interference)

### 2. Preprocessing Pipeline
- DC offset removal
- Detrending
- Band-pass / high-pass / low-pass filtering
- 50 Hz / 60 Hz notch filtering
- Resampling
- Channel selection
- Average referencing (CAR)
- Link average reference
- Bad channel exclusion
- Baseline correction
- Epoch segmentation
- Artifact rejection

### 3. Frequency Analysis
- FFT and Welch PSD computation
- Absolute and relative band power (delta/theta/alpha/beta/gamma)
- Dominant frequency, peak frequency
- Spectral centroid, bandwidth, entropy
- Spectral slope estimation
- Configurable frequency boundaries

### 4. Time-Frequency Analysis
- Short-time Fourier transform (STFT)
- Continuous wavelet transform (CWT) with Morlet wavelets
- Time-frequency spectrograms
- Configurable window length and overlap

### 5. Functional Connectivity
- Pearson correlation between channels
- Magnitude-squared coherence
- Phase-locking value (PLV)
- Phase lag index (PLI)
- Weighted phase lag index (wPLI)
- Imaginary coherence

### 6. Statistical Features
- Mean, median, variance, standard deviation
- RMS, peak-to-peak amplitude
- Skewness, kurtosis
- Zero-crossing rate
- Hjorth parameters (activity, mobility, complexity)
- Sample and approximate entropy

### 7. ML Model Predictions
- Sleep-stage classification
- Motor imagery classification
- Cognitive workload estimation
- Requires compatible validated models
- Returns "prediction unavailable" for incompatible recordings

### 8. Report Generation
- Structured JSON reports
- Includes: quality assessment, preprocessing history,
  analysis methods, computed findings, limitations
- Chart data and numerical export
- Reproducible with software versions and parameters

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

## Development Phases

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

Each phase maintains a fully functioning application.

## Scientific Validation

### Unit Tests
- File parsing, unit conversion, sampling frequency handling
- Filtering, FFT, PSD, band-power calculation
- Entropy, connectivity, statistical features
- Native C++ function correctness

### Synthetic Test Signals
- Known-frequency sine waves
- Mixed-frequency signals
- White noise
- Signals with 50 Hz interference
- Flat channels
- Signals with injected artifacts

**Permitted for testing but never presented as real human recordings.**

### Numerical Validation
- Expected spectral peaks verification
- Correct frequency-band power
- Correct amplitude units
- Python versus C++ agreement
- Filter behavior verification
- Correct missing data handling
- Reproducibility with documented tolerances

### Real-Data Validation
- End-to-end analysis on actual public EEG recordings
- Comparison with established tools (MNE-Python)
- Documented discrepancies and limitations

## Testing Requirements

### Backend Tests (pytest)
- API tests
- Invalid file tests
- Large file handling
- Session cleanup
- Analysis cancellation
- Resource limit handling

### Native Tests
- Numerical correctness
- Memory safety
- Invalid inputs
- Python bindings verification
- Performance benchmarks

### Frontend Tests
- Upload workflow
- Recording navigation
- Analysis controls
- Chart rendering
- Error states
- Report export
- Responsive layout

### End-to-End Tests
Complete workflow using actual backend processing:
1. Start Ultron
2. Upload a real EEG recording
3. Validate metadata
4. Inspect raw signals
5. Run quality assessment
6. Apply preprocessing
7. Calculate frequency features
8. Generate connectivity analysis
9. Explore visualizations
10. Export results
11. Delete the recording
12. Verify cleanup

## Docker Configuration

### docker-compose.yml
```yaml
version: "3.8"
services:
  backend:
    build: ./backend
    ports: ["8000:8000"]
    volumes: ["./data:/data"]
    environment:
      - ULTRON_DEBUG=true
  
  frontend:
    build: ./frontend
    ports: ["3000:3000"]
```

### Dockerfile (Backend)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Dockerfile (Frontend)
```dockerfile
FROM node:20-alpine
WORKDIR /app
COPY . .
RUN npm install
RUN npm run build
EXPOSE 3000
CMD ["npm", "run", "dev"]
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| ULTRON_HOST | 127.0.0.1 | Server bind address |
| ULTRON_PORT | 8000 | Server port |
| ULTRON_DEBUG | true | Reload on code change |
| ULTRON_MAX_UPLOAD_MB | 250 | Max upload size (MB) |
| ULTRON_MAX_DURATION_SEC | 3600 | Max recording duration (seconds) |
| ULTRON_MAX_CHANNELS | 256 | Max channels per recording |
| ULTRON_SAMPLING_RATE | 256.0 | Default sampling rate |
| ULTRON_SESSION_TIMEOUT_MIN | 240 | Session timeout (minutes) |
| ULTRON_CORS_ORIGINS | localhost:3000 | CORS allowed origins |

### Configuration File (config.py)
```python
from ultron.backend.app.core.config import *

# Override defaults
MAX_UPLOAD_SIZE = int(os.getenv("ULTRON_MAX_UPLOAD_MB", "250")) * 1024 * 1024
```

## Example Recordings

### Mini BrainDataset (Included)
- `samples/edf/ MiniBrain_8ch.edf` - 8-channel, 256 Hz, 30 seconds
- `samples/csv/ example.csv` - CSV format demonstration

### Public Dataset Sources
- **PhysioNet** - EEG Motor Movement/Imagery Dataset
- **Sleep-EDF** - Sleep EDF database
- **OpenNeuro** - EEG datasets
- **BCI Competition datasets**

**Respect dataset licenses and access requirements.**

## Scientific Limitations

### What Ultron Does NOT Do
- ❌ Read arbitrary thoughts or retrieve memories
- ❌ Identify individual neurons
- ❌ Diagnose neurological diseases
- ❌ Claim scalp EEG can read arbitrary cognitive states
- ❌ Present statistically invalid significance values
- ❌ Treat individual EEG samples as independent (accounts for autocorrelation)
- ❌ Present model confidence as certainty about mental state

### Known Limitations
- Scalp EEG has limited spatial resolution (skull smears signals)
- Individual variability in electrode placement affects results
- Model predictions require compatible recording conditions
- Short recordings (<30 seconds) may lack statistical power
- High-gamma band (>80 Hz) is often near noise floor
- Results depend on recording quality and preprocessing choices

### Research-Grade Only
- Ultron is a research analysis platform, not a medical diagnostic device
- Results should not be used for clinical decisions without validated clinical systems
- Functional connectivity is NOT equivalent to anatomical connectivity
- Volume conduction and referencing effects must be accounted for

## Extending the Platform

### Adding New Analysis Modules
1. Create analysis engine in `backend/app/analysis/`
2. Create router in `backend/app/analysis/router.py`
3. Add UI component in `frontend/components/`
4. Register route in `backend/app/__init__.py`
5. Add page in `frontend/app/`

### Adding New File Format Support
1. Create reader in `backend/app/ingestion/`
2. Add extension to `ALLOWED_EXTENSIONS` in config
3. Add format detection in `ingestion/router.py`
4. Add UI support in frontend

### Adding New ML Models
1. Train and validate model using appropriate dataset
2. Export to ONNX or TorchScript format
3. Add model metadata in `backend/app/models/router.py`
4. Add compatibility checks
5. Add UI model selector

## Citing Ultron

If you use Ultron in research, please cite:

```
@software{ultron2024,
  author = {Your Name},
  title = {Ultron: Brain Signal Intelligence Platform},
  year = {2024},
  howpublished = {\url{https://github.com/your-org/ultron}},
  note {Research-grade computational neuroscience platform}
}
```

## Contact and Support

- **Documentation**: https://ultron.readthedocs.io
- **Issues**: https://github.com/your-org/ultron/issues
- **Discussions**: https://github.com/your-org/ultron/discussions

---

**Ultron - Decode the electrical language of the brain.**