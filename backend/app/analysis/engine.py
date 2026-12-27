"""Analysis orchestration over actual recording data with real progress reporting."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from ..core.config import FREQUENCY_BANDS
from ..core.store import Recording, progress
from ..core.types import AnalysisRequest, EventMarker
from .spectral import finite
from .advanced import (
    analyze_microstates, cross_frequency_coupling, detect_anomalies, scalp_topography,
)
from .connectivity import analyze_connectivity
from .events import analyze_erp, events_timeline
from .quality import assess_quality
from .spectral import TimeFrequencyAnalysis, analyze_frequency
from .statistics import StatisticalFeatures, compare_features


def _window_slice(rec: Recording, time_window: Optional[List[float]]
                  ) -> Tuple[np.ndarray, float, int]:
    """Return a windowed view of the active signal plus start time and sample offset."""
    data = rec.processed_data()
    sf = rec.active_sampling_rate()
    if time_window and len(time_window) == 2:
        s0 = max(0, min(data.shape[1] - 1, int(round(float(time_window[0]) * sf))))
        s1 = max(s0 + 1, min(data.shape[1], int(round(float(time_window[1]) * sf))))
        return np.asarray(data[:, s0:s1], dtype=np.float64), sf, s0
    return np.asarray(data, dtype=np.float64), sf, 0


def _channels_or_all(rec: Recording, selected: Optional[List[str]]) -> List[str]:
    names = rec.active_channel_names()
    if not selected:
        return names
    valid = [c for c in selected if c in names]
    if not valid:
        raise ValueError("No selected channels exist in the active signal")
    return valid


def _sub_by_channels(data: np.ndarray, rec: Recording, names: List[str]) -> np.ndarray:
    all_names = rec.active_channel_names()
    idx = [all_names.index(n) for n in names]
    return data[idx]


def compute_quality(rec: Recording) -> Dict[str, Any]:
    data = np.asarray(rec.raw_data(), dtype=np.float64)
    sf = rec.raw_sampling_rate
    quality = assess_quality(data, sf, rec.metadata.channels, rec.metadata.recording_id,
                             rec.metadata.missing_data_percentage)
    rec.quality = quality
    rec.metadata.quality_score = quality.overall_score
    rec.metadata.has_artifacts = len(quality.artifact_timeline) > 0
    rec.metadata.artifact_count = len(quality.artifact_timeline)
    for ch in rec.metadata.channels:
        ch.is_good = ch.name not in quality.bad_channels
    return quality.model_dump()


def compute_overview(rec: Recording, job: Any = None) -> Dict[str, Any]:
    """Lightweight initial assessment run on upload (quality + basic spectral summary)."""
    def prog(v: float, s: str) -> None:
        if job is not None:
            progress(job, v, s)

    prog(0.1, "quality")
    q = compute_quality(rec)
    prog(0.5, "spectral_summary")
    data, sf, _ = _window_slice(rec, None)
    names = rec.active_channel_names()
    # Limit overview PSD computation to first 16 channels for speed on dense montages
    idxs = list(range(min(len(names), 16)))
    from .spectral import FrequencyAnalysis
    fa = FrequencyAnalysis(data, sf)
    bands = {}
    dom = {}
    for i in idxs:
        f, psd = fa.channel_psd(i, max_bins=300)
        bands[names[i]] = fa.compute_all_band_powers(f, psd)
        dom[names[i]] = finite(fa.compute_dominant_frequency(f, psd))
    prog(0.9, "findings")
    results = {"quality": q, "frequency": {"mean_band_power": {
        k: float(np.mean([bands[n][k] for n in bands])) for k in list(bands.values())[0]
    } if bands else {}, "dominant_frequencies": dom,
        "channels": [names[i] for i in idxs],
        "bands_hz": {k: list(v) for k, v in FREQUENCY_BANDS.items()},
        "method": "Welch PSD (overview subset, up to 16 channels)",
        "unsupported_bands": [], "band_power": bands, "spectral_features": {},
        "psd": {}, "nyquist_hz": sf / 2, "sampling_rate": sf}}
    return results


_ANALYSES: Dict[str, Callable[[Recording, Dict[str, Any], Any], Dict[str, Any]]] = {}


def register_analysis(name: str):
    def deco(fn):
        _ANALYSES[name] = fn
        return fn
    return deco


@register_analysis("quality")
def run_quality(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    progress(job, 0.5, "quality_rules")
    out = compute_quality(rec)
    progress(job, 1.0, "completed")
    return {"quality": out}


@register_analysis("frequency")
def run_frequency(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    data, sf, offset = _window_slice(rec, params.get("time_window"))
    names = _channels_or_all(rec, params.get("channels"))
    data = _sub_by_channels(data, rec, names)
    progress(job, 0.2, "welch_psd")
    bands = params.get("bands") or None
    out = analyze_frequency(
        data, sf, names, channels=names, bands=bands,
        nperseg=params.get("nperseg"), time_varying=bool(params.get("time_varying", False)),
    )
    out["time_interval"] = [round(offset / sf, 3), round((offset + data.shape[1]) / sf, 3)]
    progress(job, 1.0, "completed")
    return {"frequency": out}


@register_analysis("time_frequency")
def run_time_frequency(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    data, sf, offset = _window_slice(rec, params.get("time_window"))
    names = rec.active_channel_names()
    channel = params.get("channel") or names[0]
    if channel not in names:
        raise ValueError(f"Channel '{channel}' not found")
    idx = names.index(channel)
    method = params.get("method", "stft")
    f_min = float(params.get("f_min", 0.5))
    f_max = min(float(params.get("f_max", 80.0)), sf / 2 - 0.5)
    tf = TimeFrequencyAnalysis(data, sf)
    progress(job, 0.3, method)
    if method == "cwt":
        freqs, times, power = tf.compute_cwt(idx, f_min=f_min, f_max=f_max,
                                             n_freqs=int(params.get("n_freqs", 48)),
                                             wavelet=params.get("wavelet", "cmor1.5-1.0"))
        desc = "Morlet complex wavelet transform (pywt cmor1.5-1.0)"
    else:
        freqs, times, power = tf.compute_stft(idx, nperseg=params.get("nperseg"),
                                              noverlap=params.get("noverlap"),
                                              f_min=f_min, f_max=f_max)
        desc = "STFT (Hann window, power density µV²/Hz)"
    # Limit heatmap payload
    max_t, max_f = 400, 120
    ts = np.linspace(0, len(times) - 1, min(len(times), max_t)).astype(int)
    fs = np.linspace(0, len(freqs) - 1, min(len(freqs), max_f)).astype(int)
    grid = power[np.ix_(fs, ts)]
    out = {
        "available": True, "method": desc, "channel": channel,
        "frequencies": [round(float(v), 4) for v in freqs[fs]],
        "times_sec": [round(float(v + offset / sf), 4) for v in times[ts]],
        "power": [[round(float(v), 8) for v in row] for row in grid],
        "units": "µV²/Hz" if method == "stft" else "µV² (wavelet coefficient magnitude²)",
        "resolution_note": ("Window length determines time-frequency trade-off; "
                            "spectrogram values are smoothed by the analysis window."),
    }
    if params.get("ersp", False):
        out["ersp"] = tf.ersp(idx, rec.metadata.events,
                              t_pre=params.get("t_pre", -0.5), t_post=params.get("t_post", 1.5))
    progress(job, 1.0, "completed")
    return {"time_frequency": out}


@register_analysis("connectivity")
def run_connectivity(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    data, sf, offset = _window_slice(rec, params.get("time_window"))
    names = _channels_or_all(rec, params.get("channels"))
    data = _sub_by_channels(data, rec, names)
    progress(job, 0.25, "connectivity_matrix")
    band = params.get("band_hz")
    method = params.get("method", "pearson")
    out = analyze_connectivity(data, sf, names, method=method,
                               band=tuple(band) if band and len(band) == 2 else None,
                               threshold=float(params.get("threshold", 0.3)),
                               nperseg=params.get("nperseg"))
    out["time_interval"] = [round(offset / sf, 3), round((offset + data.shape[1]) / sf, 3)]
    progress(job, 1.0, "completed")
    return {"connectivity": out}


@register_analysis("statistics")
def run_statistics(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    data, sf, offset = _window_slice(rec, params.get("time_window"))
    names = _channels_or_all(rec, params.get("channels"))
    data = _sub_by_channels(data, rec, names)
    out: Dict[str, Any] = {}
    n = len(names)
    for i, name in enumerate(names):
        progress(job, 0.1 + 0.8 * i / max(1, n), f"statistics:{name}")
        out[name] = StatisticalFeatures.extract(data[i], complexity=bool(params.get("complexity", True)))
    progress(job, 1.0, "completed")
    return {"statistics": {"units": "µV for amplitude metrics; dimensionless for complexity",
                           "channels": out,
                           "time_interval": [round(offset / sf, 3), round((offset + data.shape[1]) / sf, 3)],
                           "complexity_parameters": {"sample_entropy_m": 2, "sample_entropy_r": "0.2×std",
                                                     "permutation_entropy_order": 3, "dfa": "linear detrend"}}}


@register_analysis("anomalies")
def run_anomalies(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    data, sf, offset = _window_slice(rec, params.get("time_window"))
    names = _channels_or_all(rec, params.get("channels"))
    data = _sub_by_channels(data, rec, names)
    progress(job, 0.4, "robust_z_windows")
    out = detect_anomalies(data, sf, names,
                           window_sec=float(params.get("window_sec", 1.0)),
                           z_threshold=float(params.get("z_threshold", 3.5)))
    progress(job, 1.0, "completed")
    return {"anomalies": out}


@register_analysis("erp")
def run_erp(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    data, sf, _ = _window_slice(rec, None)
    progress(job, 0.3, "epochs")
    out = analyze_erp(
        data, sf, rec.active_channel_names(), rec.metadata.events,
        t_pre=float(params.get("t_pre", -0.2)), t_post=float(params.get("t_post", 0.8)),
        baseline=params.get("baseline"),
        rejection_threshold_uv=params.get("rejection_threshold_uv", 150.0),
        event_label=params.get("event_label"), channels=params.get("channels"),
    )
    progress(job, 1.0, "completed")
    return {"erp": out}


@register_analysis("events")
def run_events(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    progress(job, 1.0, "events")
    return {"events": events_timeline(rec.metadata.events, rec.metadata.recording_duration)}


@register_analysis("pac")
def run_pac(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    data, sf, _ = _window_slice(rec, params.get("time_window"))
    progress(job, 0.3, "hilbert_modulation_index")
    out = cross_frequency_coupling(
        data, sf, rec.active_channel_names(),
        channel=params.get("channel") or rec.active_channel_names()[0],
        phase_band=tuple(params.get("phase_band_hz", [8, 12])),
        amp_band=tuple(params.get("amp_band_hz", [30, 80])),
        n_surrogates=int(params.get("n_surrogates", 200)),
    )
    progress(job, 1.0, "completed")
    return {"pac": out}


@register_analysis("microstates")
def run_microstates(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    data, sf, _ = _window_slice(rec, params.get("time_window"))
    progress(job, 0.4, "gfp_clustering")
    out = analyze_microstates(data, sf, rec.active_channel_names(),
                              n_states=int(params.get("n_states", 4)))
    progress(job, 1.0, "completed")
    return {"microstates": out}


@register_analysis("topography")
def run_topography(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    data, sf, _ = _window_slice(rec, params.get("time_window"))
    names = rec.active_channel_names()
    positions = {c.name: c.position for c in rec.metadata.channels if c.position}
    progress(job, 0.3, "band_power")
    from .spectral import FrequencyAnalysis, FREQUENCY_BANDS
    fa = FrequencyAnalysis(data, sf)
    bands = params.get("bands") or FREQUENCY_BANDS
    maps = {}
    for bname, (lo, hi) in bands.items():
        if lo >= sf / 2:
            continue
        vals = {}
        for i, name in enumerate(names):
            f, psd = fa.channel_psd(i, max_bins=400)
            vals[name] = fa.compute_band_power(f, psd, (lo, hi))
        maps[bname] = scalp_topography(vals, names, positions,
                                       rec.metadata.channels[0].position_source if rec.metadata.channels else "none")
    progress(job, 1.0, "completed")
    return {"topography": {"bands": maps,
                           "position_source": rec.metadata.channels[0].position_source if rec.metadata.channels else "none"}}


@register_analysis("compare")
def run_compare(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    """Compare two intervals or two channels using window-level features."""
    mode = params.get("mode", "intervals")
    window_sec = float(params.get("window_sec", 2.0))
    data, sf, _ = _window_slice(rec, None)
    names = rec.active_channel_names()
    idx_by_ch = {n: i for i, n in enumerate(names)}

    def _windows(seg: np.ndarray, channel: Optional[str] = None) -> Dict[str, List[float]]:
        win = max(16, int(round(window_sec * sf)))
        feats: Dict[str, List[float]] = {}
        for s in range(0, seg.shape[1] - win + 1, win):
            chunk = seg[:, s:s + win] if channel is None else seg[idx_by_ch[channel], s:s + win][None, :]
            rms = np.sqrt(np.mean(chunk ** 2, axis=1))
            ptp = np.ptp(chunk, axis=1)
            zcr = np.mean(np.diff(np.signbit(chunk - np.mean(chunk, axis=1, keepdims=True))) != 0, axis=1)
            feats.setdefault("rms", []).append(float(np.mean(rms)))
            feats.setdefault("peak_to_peak", []).append(float(np.mean(ptp)))
            feats.setdefault("zero_crossing_rate", []).append(float(np.mean(zcr)))
            from .spectral import FrequencyAnalysis
            fa = FrequencyAnalysis(chunk, sf)
            f, psd = fa.compute_psd_welch(0, nperseg=min(win, chunk.shape[1]))
            for bname, (lo, hi) in FREQUENCY_BANDS.items():
                feats.setdefault(f"{bname}_power", []).append(fa.compute_band_power(f, psd, (lo, hi)))
        return feats

    if mode == "channels":
        a_ch, b_ch = params.get("channel_a"), params.get("channel_b")
        if a_ch not in idx_by_ch or b_ch not in idx_by_ch:
            raise ValueError("Both channel_a and channel_b must be valid channel names")
        t = params.get("time_window")
        seg = _window_slice(rec, t)[0]
        a, b = _windows(seg, a_ch), _windows(seg, b_ch)
        label_a, label_b = a_ch, b_ch
    else:
        intervals = params.get("intervals")
        if not intervals or len(intervals) != 2:
            raise ValueError("Provide two intervals [[start, end], [start, end]] in seconds")
        a = _windows(_window_slice(rec, intervals[0])[0])
        b = _windows(_window_slice(rec, intervals[1])[0])
        label_a, label_b = str(intervals[0]), str(intervals[1])
    progress(job, 0.5, "window_features")
    comp = compare_features(a, b, alpha=float(params.get("alpha", 0.05)),
                            n_permutations=int(params.get("n_permutations", 2000)))
    progress(job, 1.0, "completed")
    return {"comparison": {"mode": mode, "a": label_a, "b": label_b,
                           "window_sec": window_sec, **comp}}


@register_analysis("all")
def run_all_available(rec: Recording, params: Dict[str, Any], job: Any) -> Dict[str, Any]:
    """Run the lightweight/standard analysis suite with real per-stage progress."""
    order = ["quality", "frequency", "connectivity", "statistics", "anomalies", "erp", "events", "topography"]
    result: Dict[str, Any] = {}
    for i, name in enumerate(order):
        progress(job, i / len(order) * 0.9, name)
        if name == "erp" and not rec.metadata.events:
            result["erp"] = {"available": False, "reason": "Recording has no event markers"}
            continue
        try:
            result.update(_ANALYSES[name](rec, {}, job))
        except Exception as exc:
            result[name] = {"available": False, "reason": f"{type(exc).__name__}: {exc}"}
    progress(job, 1.0, "completed")
    return result


def execute_analysis(rec: Recording, request: AnalysisRequest, job: Any) -> Dict[str, Any]:
    """Dispatch a job to a registered real analysis engine."""
    atype = request.analysis_type
    if atype == "overview":
        return compute_overview(rec, job)
    fn = _ANALYSES.get(atype)
    if fn is None:
        raise ValueError(f"Unknown analysis type '{atype}'. Available: overview, "
                         + ", ".join(sorted(_ANALYSES)))
    params = dict(request.parameters or {})
    if request.time_window and "time_window" not in params:
        params["time_window"] = request.time_window
    if request.channels and "channels" not in params:
        params["channels"] = request.channels
    result = fn(rec, params, job)
    # Cache by analysis type + parameter signature
    key = f"{atype}:{sorted(params.items(), key=lambda kv: str(kv[0]))}"
    if atype == "all" and isinstance(result, dict):
        rec.results_cache.update({k: v for k, v in result.items() if isinstance(v, dict)})
    else:
        rec.results_cache[atype] = result
    return result


# Re-export legacy class names for compatibility with existing imports/tests
from .spectral import FrequencyAnalysis, TimeFrequencyAnalysis  # noqa: E402
from .statistics import StatisticalFeatures  # noqa: E402
from .connectivity import ConnectivityAnalysis  # noqa: E402
