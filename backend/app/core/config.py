"""Ultron backend configuration and resource limits."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = Path(os.getenv("ULTRON_DATA_DIR", str(BASE_DIR / "data")))
SAMPLES_DIR = DATA_DIR / "samples"
MODELS_DIR = Path(os.getenv("ULTRON_MODELS_DIR", str(DATA_DIR / "models")))
TEMP_DIR = Path(os.getenv("ULTRON_TEMP_DIR", str(BASE_DIR / "temp")))

HOST = os.getenv("ULTRON_HOST", "127.0.0.1")
PORT = int(os.getenv("ULTRON_PORT", "8000"))
DEBUG = os.getenv("ULTRON_DEBUG", "false").lower() == "true"
API_V1_PREFIX = "/api/v1"

# Resource limits (configurable via environment)
MAX_UPLOAD_SIZE = int(os.getenv("ULTRON_MAX_UPLOAD_MB", "250")) * 1024 * 1024
MAX_RECORDING_DURATION = float(os.getenv("ULTRON_MAX_DURATION_SEC", "3600"))
MAX_CHANNELS = int(os.getenv("ULTRON_MAX_CHANNELS", "256"))
MAX_TOTAL_SAMPLES = int(os.getenv("ULTRON_MAX_TOTAL_SAMPLES", "60000000"))
MAX_CONCURRENT_JOBS = int(os.getenv("ULTRON_MAX_JOBS", "2"))
ANALYSIS_TIMEOUT_SEC = float(os.getenv("ULTRON_ANALYSIS_TIMEOUT_SEC", "900"))
SESSION_TIMEOUT_MINUTES = float(os.getenv("ULTRON_SESSION_TIMEOUT_MIN", "240"))
CLEANUP_INTERVAL_SEC = 60.0

MIN_SAMPLING_RATE = 2.0
MAX_SAMPLING_RATE = 20000.0
MIN_DURATION_SEC = 0.1

ALLOWED_EXTENSIONS = {
    ".edf", ".edf+", ".bdf", ".csv", ".fif", ".fif.gz",
    ".vhdr", ".eeg", ".vmrk", ".set", ".fdt", ".mat", ".gdf", ".zip",
}
COMPANION_EXTENSIONS = {".vhdr", ".eeg", ".vmrk", ".set", ".fdt"}

FREQUENCY_BANDS = {
    "delta": (0.5, 4.0),
    "theta": (4.0, 8.0),
    "alpha": (8.0, 13.0),
    "beta": (13.0, 30.0),
    "gamma": (30.0, 100.0),
}
BAND_COLORS = {
    "delta": "#5B8CFF",
    "theta": "#37C6D0",
    "alpha": "#42C98B",
    "beta": "#E8B45A",
    "gamma": "#EF6471",
}
CHANNEL_PALETTE = [
    "#5B8CFF", "#37C6D0", "#42C98B", "#E8B45A", "#EF6471",
    "#A78BFA", "#60A5FA", "#F472B6", "#34D399", "#FBBF24",
    "#818CF8", "#22D3EE", "#FB7185", "#4ADE80", "#C084FC",
    "#93C5FD", "#F9A8D4", "#FCD34D", "#5EEAD4", "#CBD5E1",
]

CORS_ORIGINS = [
    o.strip() for o in os.getenv(
        "ULTRON_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001",
    ).split(",") if o.strip()
]

ULTRON_VERSION = "1.0.0"

# Standard 10-20 electrode positions (x, y, z in normalized spherical coordinates,
# y anterior, x right, z superior). Only populated for canonical 10-20 names.
STANDARD_10_20_POS = {
    "Fp1": (-0.30, 0.78, 0.54), "Fp2": (0.30, 0.78, 0.54),
    "F7": (-0.65, 0.52, 0.55), "F3": (-0.40, 0.51, 0.76),
    "Fz": (0.00, 0.50, 0.87), "F4": (0.40, 0.51, 0.76),
    "F8": (0.65, 0.52, 0.55),
    "T3": (-0.86, 0.02, 0.50), "C3": (-0.56, 0.02, 0.83),
    "Cz": (0.00, 0.02, 1.00), "C4": (0.56, 0.02, 0.83),
    "T4": (0.86, 0.02, 0.50),
    "T5": (-0.68, -0.54, 0.49), "P3": (-0.42, -0.57, 0.71),
    "Pz": (0.00, -0.58, 0.82), "P4": (0.42, -0.57, 0.71),
    "T6": (0.68, -0.54, 0.49),
    "O1": (-0.28, -0.80, 0.53), "O2": (0.28, -0.80, 0.53),
    "A1": (-0.98, 0.00, -0.10), "A2": (0.98, 0.00, -0.10),
    "M1": (-0.98, 0.00, -0.10), "M2": (0.98, 0.00, -0.10),
    # Common 10-10 / extended names mapped when present
    "F9": (-0.78, 0.62, 0.10), "F10": (0.78, 0.62, 0.10),
    "FC1": (-0.28, 0.38, 0.88), "FC2": (0.28, 0.38, 0.88),
    "FC5": (-0.66, 0.36, 0.66), "FC6": (0.66, 0.36, 0.66),
    "CP1": (-0.28, -0.36, 0.89), "CP2": (0.28, -0.36, 0.89),
    "CP5": (-0.66, -0.36, 0.66), "CP6": (0.66, -0.36, 0.66),
    "FT7": (-0.80, 0.32, 0.51), "FT8": (0.80, 0.32, 0.51),
    "TP7": (-0.80, -0.32, 0.51), "TP8": (0.80, -0.32, 0.51),
    "Fpz": (0.00, 0.82, 0.57), "AFz": (0.00, 0.68, 0.73),
    "FCz": (0.00, 0.35, 0.94), "CPz": (0.00, -0.35, 0.94),
    "POz": (0.00, -0.72, 0.69), "Oz": (0.00, -0.86, 0.51),
    "T7": (-0.86, 0.02, 0.50), "T8": (0.86, 0.02, 0.50),
    "P7": (-0.68, -0.54, 0.49), "P8": (0.68, -0.54, 0.49),
    "F1": (-0.22, 0.56, 0.80), "F2": (0.22, 0.56, 0.80),
    "C1": (-0.30, 0.02, 0.95), "C2": (0.30, 0.02, 0.95),
    "P1": (-0.22, -0.61, 0.76), "P2": (0.22, -0.61, 0.76),
    "F5": (-0.56, 0.53, 0.64), "F6": (0.56, 0.53, 0.64),
    "C5": (-0.70, 0.02, 0.71), "C6": (0.70, 0.02, 0.71),
    "P5": (-0.56, -0.58, 0.59), "P6": (0.56, -0.58, 0.59),
    "O9": (-0.16, -0.86, 0.48), "O10": (0.16, -0.86, 0.48),
    "ECG": None, "EOG": None, "EMG": None,
}
