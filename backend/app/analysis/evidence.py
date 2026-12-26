"""Evidence-typed finding builder.

Every finding is strictly derived from computed results or explicit unavailability
checks. No free-form or LLM-generated neurological claims are produced.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..core.types import EvidenceFinding, QualityAssessment, RecordingMetadata


def _limitations(quality: Optional[QualityAssessment]) -> List[str]:
    out: List[str] = []
    if quality is None:
        out.append("Signal quality has not been assessed")
        return out
    if quality.overall_score is not None and quality.overall_score < 80:
        out.append(f"Quality score {quality.overall_score}/100 (below good threshold 80)")
    if quality.bad_channels:
        out.append(f"Flagged channels: {', '.join(quality.bad_channels)}")
    if quality.artifact_timeline:
        out.append(f"{len(quality.artifact_timeline)} suspected artifact seconds flagged")
    if quality.missing_data_percentage > 0:
        out.append(f"{quality.missing_data_percentage:.2f}% missing/non-finite samples")
    return out


def build_findings(
    metadata: RecordingMetadata,
    quality: Optional[QualityAssessment],
    results: Dict[str, Any],
    models: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    findings: List[EvidenceFinding] = []
    lim = _limitations(quality)
    ch_names = [c.name for c in metadata.channels]

    def add(**kwargs: Any) -> None:
        findings.append(EvidenceFinding(**kwargs))

    # MEASURED
    add(title="Sampling frequency", value=metadata.sampling_frequency, units="Hz",
        evidence="MEASURED", method="File header / explicit CSV configuration",
        input_channels=[], parameters={}, quality_limitations=[],
        visualization="overview")
    add(title="Recording duration", value=round(metadata.recording_duration, 3), units="s",
        evidence="MEASURED", method="samples / sampling_frequency",
        input_channels=[], parameters={}, quality_limitations=[],
        visualization="signals")
    add(title="Channel count", value=metadata.n_channels, units="channels",
        evidence="MEASURED", method="File header / channel configuration",
        input_channels=ch_names, parameters={}, quality_limitations=[],
        visualization="channels")
    add(title="Nyquist frequency", value=round(metadata.sampling_frequency / 2, 3), units="Hz",
        evidence="COMPUTED", method="sampling_frequency / 2",
        input_channels=[], parameters={}, quality_limitations=[],
        visualization="spectrum")

    # QUALITY (COMPUTED / UNAVAILABLE)
    if quality is not None and quality.overall_score is not None:
        add(title="Signal quality score", value=quality.overall_score, units="points / 100",
            evidence="COMPUTED", method=quality.score_rule,
            input_channels=[c.name for c in metadata.channels if c.is_good],
            parameters={"bad_channels": quality.bad_channels},
            quality_limitations=lim, visualization="quality")
        if quality.bad_channels:
            add(title="Channels flagged as unusable", value=quality.bad_channels, units=None,
                evidence="COMPUTED", method="flat / saturation / amplitude rules",
                input_channels=quality.bad_channels, parameters={},
                quality_limitations=lim, visualization="quality")
    else:
        add(title="Signal quality score", value=None, evidence="UNAVAILABLE",
            method="quality assessment", input_channels=ch_names,
            quality_limitations=lim, visualization="quality",
            reason="Quality assessment has not been run")

    # SPECTRAL
    freq = results.get("frequency")
    if freq and freq.get("band_power"):
        mean_bp = freq.get("mean_band_power", {})
        strongest = max((k for k in mean_bp if k.endswith("_relative")),
                        key=lambda k: mean_bp[k], default=None)
        if strongest:
            add(title="Dominant relative frequency band", value=strongest.replace("_relative", ""),
                units=f"{100*mean_bp[strongest]:.1f}% of total band power",
                evidence="COMPUTED", method=freq["method"],
                input_channels=freq.get("channels", []),
                parameters={"bands_hz": freq.get("bands_hz")},
                quality_limitations=lim, confidence_or_uncertainty="Descriptive statistic; no population inference",
                visualization="spectrum")
        for name, feats in list(freq.get("spectral_features", {}).items())[:8]:
            if feats.get("individual_alpha_peak_hz") is not None:
                add(title=f"Individual alpha peak ({name})",
                    value=round(feats["individual_alpha_peak_hz"], 2), units="Hz",
                    evidence="COMPUTED", method="Parabolic interpolation of Welch PSD peak in 8–13 Hz "
                                               "with 1.5x median prominence criterion",
                    input_channels=[name], parameters={"alpha_band_hz": [8, 13]},
                    quality_limitations=lim, visualization="spectrum")
        add(title="Unsupported frequency bands", value=freq.get("unsupported_bands", []),
            evidence="UNAVAILABLE", method="Nyquist / bandwidth check",
            input_channels=freq.get("channels", []), parameters={"nyquist_hz": freq.get("nyquist_hz")},
            quality_limitations=[], visualization="spectrum",
            reason="Band lies above Nyquist or below the minimum supported frequency")
    else:
        add(title="Frequency analysis", value=None, evidence="UNAVAILABLE",
            method="Welch PSD", input_channels=ch_names, quality_limitations=lim,
            visualization="spectrum", reason="Frequency analysis has not been run on this interval")

    # CONNECTIVITY
    conn = results.get("connectivity")
    if conn and conn.get("available"):
        gm = conn.get("graph_metrics", {})
        add(title=f"Functional connectivity ({conn['method']})",
            value={"density": gm.get("density"), "mean_clustering": gm.get("mean_clustering"),
                   "global_efficiency": gm.get("global_efficiency")},
            units="graph metrics at threshold " + str(conn.get("threshold")),
            evidence="COMPUTED", method=f"{conn['method']}; {gm.get('threshold_rule', '')}",
            input_channels=conn.get("channels", []),
            parameters={"band_hz": conn.get("band_hz"), "threshold": conn.get("threshold")},
            quality_limitations=lim + ["Volume conduction and common reference confounds apply"],
            confidence_or_uncertainty="Association measure only; not causal or anatomical connectivity",
            visualization="connectivity")
    else:
        add(title="Functional connectivity", value=None, evidence="UNAVAILABLE",
            method=conn.get("method", "connectivity") if conn else "connectivity",
            input_channels=ch_names, quality_limitations=lim,
            visualization="connectivity",
            reason=(conn or {}).get("reason", "Connectivity analysis has not been run"))

    # TIME-FREQUENCY
    tf = results.get("time_frequency")
    if tf and tf.get("available"):
        add(title="Time-frequency spectrogram", value=f"{len(tf.get('frequencies', []))} frequency bins",
            units="bins", evidence="COMPUTED", method=tf.get("method", ""),
            input_channels=[tf.get("channel", "")], parameters={"channel": tf.get("channel")},
            quality_limitations=lim, visualization="time_frequency")
    elif tf and not tf.get("available"):
        add(title="Time-frequency spectrogram", value=None, evidence="UNAVAILABLE",
            method="STFT / CWT", input_channels=ch_names, quality_limitations=lim,
            visualization="time_frequency", reason=tf.get("reason", "Unavailable"))

    # ERP
    erp = results.get("erp")
    if erp and not erp.get("available"):
        add(title="Event-related potentials", value=None, evidence="UNAVAILABLE",
            method="Event-locked trial averaging", input_channels=ch_names,
            quality_limitations=lim, visualization="events", reason=erp.get("reason", ""))
    elif erp and erp.get("available"):
        n_trials = max((v.get("n_trials", 0) for v in erp.get("channels", {}).values()), default=0)
        add(title="Event-related average", value=f"{n_trials} trials averaged", units="trials",
            evidence="COMPUTED", method=erp.get("method", ""),
            input_channels=[k for k, v in erp.get("channels", {}).items() if v.get("available")],
            parameters={"t_pre_sec": erp.get("t_pre_sec"), "t_post_sec": erp.get("t_post_sec")},
            quality_limitations=lim, visualization="events")

    # TOPOGRAPHY
    topo = results.get("topography")
    if topo and not topo.get("available"):
        add(title="Scalp topography", value=None, evidence="UNAVAILABLE",
            method="IDW spherical interpolation", input_channels=ch_names,
            quality_limitations=lim, visualization="brain_map", reason=topo.get("reason", ""))

    # ANOMALIES
    anom = results.get("anomalies")
    if anom and anom.get("available"):
        add(title="Signal anomalies", value=anom.get("n_anomalies"), units="segments",
            evidence="COMPUTED", method=anom.get("method", ""),
            input_channels=ch_names, parameters={"window_sec": anom.get("window_sec"),
                                                "z_threshold": anom.get("z_threshold")},
            quality_limitations=lim + ["Statistical signal anomalies only; no clinical diagnosis"],
            visualization="quality")

    # MODELS
    for m in (models or []):
        if m.get("prediction_unavailable"):
            add(title=f"Model prediction: {m.get('model_name')}", value=None,
                evidence="UNAVAILABLE", method="Model compatibility check",
                input_channels=[], parameters={"model_version": m.get("model_version")},
                quality_limitations=lim, visualization="models",
                reason="; ".join(m.get("incompatibility_reasons", [])))
        else:
            add(title=f"Model prediction: {m.get('model_name')}",
                value=m.get("prediction"), units=None,
                evidence="PREDICTED", method=f"Validated model {m.get('model_name')} v{m.get('model_version')}",
                input_channels=m.get("required_channels", []),
                parameters={}, quality_limitations=lim,
                confidence_or_uncertainty=("Calibrated model probability, not certainty about a person's state"
                                           if m.get("confidence") is not None else "Not calibrated"),
                visualization="models")

    return [f.model_dump() for f in findings]
