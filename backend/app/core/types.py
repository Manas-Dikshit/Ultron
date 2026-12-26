"""Ultron API schemas and evidence-typed result structures."""

from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field, ConfigDict


class _StrictModel(BaseModel):
    model_config = ConfigDict(protected_namespaces=(), extra="allow")


class ChannelInfo(_StrictModel):
    name: str
    channel_type: str = "EEG"
    units: str = "µV"          # canonical storage units
    original_units: str = "µV"
    physical_min: Optional[float] = None
    physical_max: Optional[float] = None
    position: Optional[List[float]] = None  # normalized [x, y, z]
    position_source: str = "none"           # montage | recording | custom | none
    is_good: bool = True


class EventMarker(_StrictModel):
    onset: float               # seconds from recording start
    duration: float = 0.0
    description: str = ""
    sample: Optional[int] = None


class RecordingMetadata(_StrictModel):
    recording_id: str = ""
    file_origin: str = ""
    file_format: str = ""
    session_id: str = ""
    sampling_frequency: float = 0.0
    recording_duration: float = 0.0
    n_channels: int = 0
    n_samples: int = 0
    channels: List[ChannelInfo] = Field(default_factory=list)
    recording_start_time: Optional[str] = None
    reference: Optional[str] = None
    montage: Optional[str] = None
    existing_filters: Optional[str] = None
    events: List[EventMarker] = Field(default_factory=list)
    event_count: int = 0
    missing_data_percentage: float = 0.0
    preprocessed: bool = False
    quality_score: Optional[float] = None
    has_artifacts: bool = False
    artifact_count: int = 0
    analysis_status: str = "uploaded"
    units: str = "µV"
    warnings: List[str] = Field(default_factory=list)


class ProcessingStep(_StrictModel):
    step_type: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    applied: bool = True
    order: int = 0


class PreprocessingConfig(_StrictModel):
    steps: List[ProcessingStep] = Field(default_factory=list)
    preserve_original: bool = True


class AnalysisRequest(_StrictModel):
    analysis_type: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    channels: Optional[List[str]] = None
    time_window: Optional[List[float]] = None


class AnalysisResult(_StrictModel):
    analysis_id: str
    recording_id: str
    analysis_type: str
    status: str = "queued"
    progress: float = 0.0
    results: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class QualityFlag(_StrictModel):
    flag_type: str
    severity: Literal["info", "warning", "critical"]
    channel: Optional[str] = None
    description: str
    value: Optional[float] = None
    rule: Optional[str] = None
    start_sec: Optional[float] = None
    end_sec: Optional[float] = None


class QualityAssessment(_StrictModel):
    recording_id: str
    overall_score: Optional[float] = None
    score_rule: str = ""
    channel_flags: List[QualityFlag] = Field(default_factory=list)
    channel_scores: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    artifact_timeline: List[Dict[str, Any]] = Field(default_factory=list)
    noise_characteristics: Dict[str, float] = Field(default_factory=dict)
    missing_data_percentage: float = 0.0
    bad_channels: List[str] = Field(default_factory=list)


class EvidenceFinding(_StrictModel):
    title: str
    value: Any
    units: Optional[str] = None
    evidence: Literal["MEASURED", "COMPUTED", "PREDICTED", "HYPOTHESIS", "UNAVAILABLE"]
    method: str
    input_channels: List[str] = Field(default_factory=list)
    time_interval: Optional[List[float]] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    quality_limitations: List[str] = Field(default_factory=list)
    confidence_or_uncertainty: Optional[str] = None
    visualization: Optional[str] = None
    reason: Optional[str] = None


class SpectralAnalysis(_StrictModel):
    channel_name: str
    method: str = "welch"
    frequencies: List[float] = Field(default_factory=list)
    psd: List[float] = Field(default_factory=list)
    band_power: Dict[str, float] = Field(default_factory=dict)
    dominant_frequency: float = 0.0
    peak_frequency: float = 0.0
    spectral_centroid: Optional[float] = None
    spectral_entropy: Optional[float] = None


class ConnectivityMatrix(_StrictModel):
    recording_id: str
    method: str
    channels: List[str] = Field(default_factory=list)
    matrix: List[List[float]] = Field(default_factory=list)
    threshold: float = 0.0
    frequency_band: Optional[List[float]] = None
    graph_metrics: Dict[str, Any] = Field(default_factory=dict)


class ModelPrediction(_StrictModel):
    model_name: str
    model_version: str
    prediction: Optional[str] = None
    confidence: Optional[float] = None
    class_probabilities: Dict[str, float] = Field(default_factory=dict)
    input_features: Dict[str, float] = Field(default_factory=dict)
    explanation: str = ""
    prediction_unavailable: bool = False
    incompatibility_reasons: List[str] = Field(default_factory=list)
