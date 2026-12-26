"""Ultron - Brain Signal Intelligence Platform - Backend Configuration"""

import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
SAMPLES_DIR = DATA_DIR / "samples"
MODELS_DIR = DATA_DIR / "models"
TEMP_DIR = BASE_DIR / "temp"

# Server configuration
HOST = os.getenv("ULTRON_HOST", "127.0.0.1")
PORT = int(os.getenv("ULTRON_PORT", "8000"))
DEBUG = os.getenv("ULTRON_DEBUG", "True").lower() == "true"

# File upload settings
MAX_UPLOAD_SIZE = 500 * 1024 * 1024  # 500MB
ALLOWED_EXTENSIONS = {".edf", ".edf+", ".bdf", ".csv", ".fif", ".vhdr", ".eeg", ".vmrk", ".set", ".fdt", ".mat"}
MAX_RECORDING_DURATION = 3600  # 1 hour in seconds
MAX_CHANNELS = 256

# Processing settings
DEFAULT_SAMPLING_RATE = 250  # Hz
MIN_SAMPLING_RATE = 1  # Hz
MAX_SAMPLING_RATE = 10000  # Hz

# Quality assessment thresholds
FLAT_CHANNEL_THRESHOLD = 1e-6  # V
SATURATION_THRESHOLD = 0.95  # proportion of samples at max value
NOISE_THRESHOLD = 50  # µV peak-to-peak
POWER_LINE_FREQ = 50  # Hz (or 60)

# Frequency bands
FREQUENCY_BANDS = {
    "delta": (0.5, 4.0),
    "theta": (4.0, 8.0),
    "alpha": (8.0, 13.0),
    "beta": (13.0, 30.0),
    "gamma": (30.0, 100.0),
}

# Standard electrode montages
STANDARD_MONTAGES = {
    "standard_10_20": "10-20 International System",
    "standard_10_10": "10-10 International System",
}

# Logging
LOG_LEVEL = os.getenv("ULTRON_LOG_LEVEL", "INFO")
LOG_DIR = BASE_DIR / "logs"

# Session settings
SESSION_TIMEOUT_MINUTES = 60 * 24  # 24 hours
TEMP_FILE_EXPIRY_MINUTES = 60  # 1 hour

# CORS settings
CORS_ORIGINS = os.getenv(
    "ULTRON_CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000"
).split(",")

# API routes
API_V1_PREFIX = "/api/v1"

# Model directory
MODELS_AVAILABLE = {
    "sleep_staging": False,
    "motor_imagery": False,
    "cognitive_workload": False,
}
