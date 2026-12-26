"""Ultron - Brain Signal Intelligence Platform - Core Type Definitions"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ChannelInfo(BaseModel):
    """Information about a single EEG channel."""
    name: str
    channel_type: str = "EEG"  # EEG, EOG, EMG, ECG, etc.
    physical_min: float = 0.0
    physical_max: float = 0.0
    units: str = "µV"
    is_good: bool = True


class RecordingMetadata(BaseModel):
    """Metadata for an uploaded EEG recording."""
    recording_id: int = 0
    file_origin: str = ""
    file_path: Optional[str] = None
    session_id: str = "default"
    
    # Signal properties
    sampling_frequency: float = 256.0  # Hz
    recording_duration: float = 0.0  # seconds
    n_channels: int = 0
    
    # Channel information
    channels: List[ChannelInfo] = []
    
    # Preprocessing state
    preprocessed: bool = False
    reference_montaged: bool = False
    
    # Quality assessment
    quality_score: Optional[float] = None
    has_artifacts: bool = False
    artifact_count: int = 0
    
    # Event annotations
    events: List[Dict[str, Any]] = []
    
    # Analysis state
    analysis_status: str = "uploaded"  # uploaded, analyzing, completed, failed
    
    def dict(self):
        return self.model_dump()


class SignalChunk(BaseModel):
    """A chunk of signal data for windowed retrieval."""
    channel_name: str
    start_sample: int
    end_sample: int
    sampling_rate: float
    data: List[float]  # numpy array would be better but this is JSON serializable


class ProcessingStep(BaseModel):
    """A single processing step in the pipeline."""
    step_type: str  # filter, resample, reference, epoch, etc.
    parameters: Dict[str, Any]
    applied: bool = False
    order: int = 0


class PreprocessingConfig(BaseModel):
    """Configuration for the preprocessing pipeline."""
    steps: List[ProcessingStep] = []
    preserve_original: bool = True
    
    def dict(self):
        return self.model_dump()


class AnalysisRequest(BaseModel):
    """Request to run an analysis."""
    analysis_type: str  # frequency, time_frequency, connectivity, etc.
    parameters: Dict[str, Any] = {}
    channels: Optional[List[str]] = None  # None = all channels
    time_window: Optional[List[float]] = None  # [start_sec, end_sec]


class AnalysisResult(BaseModel):
    """Result of an analysis."""
    analysis_id: str
    recording_id: int
    analysis_type: str
    status: str  # queued, running, completed, failed
    progress: float = 0.0
    results: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class QualityFlag(BaseModel):
    """A quality flag for a channel or recording."""
    flag_type: str  # flat, saturated, noisy, high_power_line, etc.
    severity: str  # info, warning, critical
    channel: Optional[str] = None  # None = recording-level
    description: str
    value: Optional[float] = None


class QualityAssessment(BaseModel):
    """Signal quality assessment results."""
    recording_id: int
    overall_score: float
    channel_flags: List[QualityFlag] = []
    artifact_timeline: List[Dict[str, Any]] = []
    noise_characteristics: Dict[str, float] = {}
    missing_data_percentage: float = 0.0


class SpectralAnalysis(BaseModel):
    """Frequency domain analysis results."""
    channel_name: str
    method: str  # fft, welch, multitaper
    frequencies: List[float]
    psd: List[float]
    band_power: Dict[str, float]
    dominant_frequency: float
    peak_frequency: float
    spectral_centroid: Optional[float] = None
    spectral_entropy: Optional[float] = None


class ConnectivityMatrix(BaseModel):
    """Functional connectivity analysis results."""
    recording_id: int
    method: str  # correlation, coherence, plv, etc.
    frequencies: Optional[List[float]] = None
    channels: List[str]
    matrix: List[List[float]]  # 2D numpy array as nested lists
    strength_threshold: float = 0.0


class ModelPrediction(BaseModel):
    """ML model prediction output."""
    model_name: str
    model_version: str
    prediction: str
    confidence: float
    class_probabilities: Dict[str, float]
    input_features: Dict[str, float]
    explanation: str