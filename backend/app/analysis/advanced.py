"""Anomaly detection, cross-frequency coupling, microstates and scalp topography."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy import signal as scipy_signal
from scipy import stats as scipy_stats

from ..core.config import FREQUENCY_BANDS
from .spectral import finite, band_power
from .connectivity import bandpass


def detect_anomalies(
    data: np.ndarray, sf: float, channel_names: List[str],
    window_sec: float = 1.0, z_threshold: float = 3.5,
    max_events: int = 200,
) -> Dict[str, Any]:
    """Unsupervised segment-level anomaly detection with documented criteria.

    Detected events are signal anomalies only — never clinical diagnoses.
    """
    n_ch, n_samp = data.shape
    win = max(8, int(round(window_sec * sf)))
    n_win = n_samp // win
    if n_win < 3:
        return {"available": False, "reason": "Recording too short for segment-level anomaly detection",
                "anomalies": []}
    segs = np.array([np.where(np.isfinite(data[:, w*win:(w+1)*win]), data[:, w*win:(w+1)*win], 0.0)
                     for w in range(n_win)])  # (n_win, ch, win)
    rms = np.sqrt(np.mean(segs ** 2, axis=2))           # (n_win, ch)
    ptp = np.ptp(segs, axis=2)
    step = np.abs(np.mean(segs[:, :, -min(10, win):], axis=2)
                  - np.mean(segs[:, :, :min(10, win)], axis=2))
    # High-frequency energy ratio per window per channel
    try:
        f, _, Z = scipy_signal.stft(data, fs=sf, nperseg=min(win, n_samp),
                                    noverlap=0, boundary=None, axis=1)
        hf = np.sum(np.abs(Z[f >= 35]) ** 2, axis=0)
        lf = np.sum(np.abs(Z[(f >= 4) & (f <= 30)]) ** 2, axis=0)
        hf_ratio = np.median(hf / np.maximum(lf, 1e-12), axis=0)
        # Pad/truncate to n_win
        hf_ratio = np.resize(hf_ratio, n_win)
    except Exception:
        hf_ratio = np.zeros(n_win)

    robust_z = lambda a: (a - np.median(a)) / max(1.4826 * np.median(np.abs(a - np.median(a))), 1e-9)
    z_rms = robust_z(rms)
    z_ptp = robust_z(ptp)
    z_step = robust_z(step)
    z_hf = robust_z(hf_ratio)

    anomalies: List[Dict[str, Any]] = []
    for w in range(n_win):
        reasons = []
        ch_list = []
        metrics: Dict[str, Any] = {}
        # Global amplitude burst (majority of channels elevated)
        global_z = float(np.median(z_rms[w]))
        if global_z > z_threshold:
            reasons.append("broadband_amplitude_burst")
            ch_list = list(channel_names)
            metrics["median_channel_rms_robust_z"] = round(global_z, 2)
        # Single-channel outlier segment
        outlier_ch = np.where(np.maximum.reduce([z_rms[w], z_ptp[w]]) > z_threshold)[0]
        if len(outlier_ch) > 0 and len(outlier_ch) < max(2, n_ch // 2):
            reasons.append("outlier_channel_segment")
            ch_list = [channel_names[i] for i in outlier_ch]
            metrics["max_channel_rms_robust_z"] = round(float(np.max(z_rms[w, outlier_ch])), 2)
        # Abrupt amplitude step (channel or global)
        step_ch = np.where(z_step[w] > z_threshold)[0]
        if len(step_ch) >= max(1, n_ch // 3):
            reasons.append("abrupt_amplitude_change")
            ch_list = sorted(set(ch_list) | set(channel_names[i] for i in step_ch))
            metrics["median_step_robust_z"] = round(float(np.median(z_step[w, step_ch])), 2)
        # Unusual high-frequency content
        hf_ch = np.where(z_hf > z_threshold)[0]
        if len(hf_ch) >= max(2, n_ch // 2):
            reasons.append("high_frequency_burst")
            metrics["hf_lf_ratio_robust_z"] = round(float(np.median(z_hf[hf_ch])), 2)
        if reasons:
            severity = "high" if float(np.max(np.abs(z_rms[w]))) > 2 * z_threshold else "moderate"
            anomalies.append({
                "start_sec": round(w * win / sf, 3),
                "end_sec": round((w + 1) * win / sf, 3),
                "detection_methods": sorted(set(reasons)),
                "affected_channels": sorted(set(ch_list))[:16],
                "severity": severity,
                "severity_rule": f"high if max |robust z| > {2*z_threshold}, else moderate",
                "supporting_measurements": metrics,
                "interpretation": "Signal anomaly only; not a neurological or clinical finding.",
            })
            if len(anomalies) >= max_events:
                break

    return {
        "available": True,
        "method": "Window-level robust z-scores (MAD-scaled) of channel RMS, peak-to-peak, "
                  "within-window step and 35–100 Hz / 4–30 Hz power ratio",
        "window_sec": window_sec, "z_threshold": z_threshold,
        "n_windows": n_win, "n_anomalies": len(anomalies),
        "anomalies": anomalies,
        "limitations": ["Threshold-based unsupervised detection; sensitive to non-stationary baselines.",
                        "No medical diagnostic interpretation is provided."],
    }


def cross_frequency_coupling(
    data: np.ndarray, sf: float, channel_names: List[str],
    channel: str, phase_band: Tuple[float, float] = (8.0, 12.0),
    amp_band: Tuple[float, float] = (30.0, 80.0),
    n_surrogates: int = 200, seed: int = 42,
) -> Dict[str, Any]:
    """Phase-amplitude coupling via Tort et al. modulation index with phase-shuffle surrogates."""
    if channel not in channel_names:
        raise ValueError(f"Channel '{channel}' not found")
    x = np.asarray(data[channel_names.index(channel)], dtype=np.float64)
    nyq = sf / 2
    if phase_band[1] >= nyq or amp_band[0] >= nyq:
        return {"available": False, "reason": "Requested bands exceed the Nyquist frequency"}
    phase_sig = bandpass(x[None, :], sf, phase_band[0], min(phase_band[1], nyq - 1))[0]
    amp_sig = bandpass(x[None, :], sf, amp_band[0], min(amp_band[1], nyq - 1))[0]
    phase = np.angle(scipy_signal.hilbert(phase_sig))
    amp = np.abs(scipy_signal.hilbert(amp_sig))
    n_bins = 18
    edges = np.linspace(-np.pi, np.pi, n_bins + 1)
    bin_idx = np.clip(np.digitize(phase, edges) - 1, 0, n_bins - 1)

    def modulation_index(ph: np.ndarray, a: np.ndarray) -> float:
        idx = np.clip(np.digitize(ph, edges) - 1, 0, n_bins - 1)
        means = np.array([a[idx == b].mean() if np.any(idx == b) else 0.0 for b in range(n_bins)])
        p = means / max(float(means.sum()), 1e-15)
        h = -float(np.sum(p * np.log(np.maximum(p, 1e-15))))
        return float((np.log(n_bins) - h) / np.log(n_bins))

    mi = modulation_index(phase, amp)
    rng = np.random.default_rng(seed)
    null = np.empty(n_surrogates)
    for i in range(n_surrogates):
        shift = int(rng.integers(1, len(phase)))
        null[i] = modulation_index(np.roll(phase, shift), amp)
    p_sur = float((1 + np.count_nonzero(null >= mi)) / (n_surrogates + 1))
    mean_amp = np.array([amp[bin_idx == b].mean() if np.any(bin_idx == b) else 0.0 for b in range(n_bins)])
    return {
        "available": True,
        "channel": channel,
        "phase_band_hz": list(phase_band), "amplitude_band_hz": list(amp_band),
        "modulation_index": mi,
        "surrogate_mean": float(np.mean(null)),
        "surrogate_std": float(np.std(null)),
        "surrogate_p": p_sur,
        "phase_bin_mean_amplitude_uv": [finite(v) for v in mean_amp],
        "n_surrogates": n_surrogates,
        "method": "Tort et al. (2010) modulation index; circularly shifted phase surrogates",
        "limitations": [
            "PAC can arise from sharp waveform shape, artifacts, or volume-conducted signals "
            "without true cross-frequency neuronal coupling.",
            "Surrogate p-value tests deviation from shifted-phase null, not physiological mechanism.",
        ],
    }


def global_field_power(data: np.ndarray) -> np.ndarray:
    """GFP = spatial standard deviation across EEG channels at each time point."""
    return np.sqrt(np.mean(np.square(data - np.mean(data, axis=0, keepdims=True)), axis=0))


def analyze_microstates(
    data: np.ndarray, sf: float, channel_names: List[str],
    n_states: int = 4, window_sec: float = 2.0, max_windows: int = 400,
    random_state: int = 42,
) -> Dict[str, Any]:
    """EEG microstate segmentation via k-means on normalized topographic maps."""
    n_ch = data.shape[0]
    if n_ch < 4:
        return {"available": False,
                "reason": "Microstate topography clustering requires at least 4 channels"}
    from sklearn.cluster import KMeans
    gfp = global_field_power(data)
    win = max(16, int(round(window_sec * sf)))
    starts = np.arange(0, data.shape[1] - win + 1, max(1, win // 2))[:max_windows]
    maps = np.array([
        data[:, s:s + win][:, gfp[s:s + win] >= np.quantile(gfp[s:s + win], 0.5)].mean(axis=1)
        if np.any(gfp[s:s + win] >= np.quantile(gfp[s:s + win], 0.5))
        else data[:, s:s + win].mean(axis=1)
        for s in starts
    ])
    maps = maps - maps.mean(axis=1, keepdims=True)
    norms = np.linalg.norm(maps, axis=1, keepdims=True)
    maps = maps / np.maximum(norms, 1e-12)
    k = min(n_states, len(maps))
    km = KMeans(n_clusters=k, random_state=random_state, n_init=10).fit(maps)
    prototypes = km.cluster_centers_
    prototypes = prototypes / np.maximum(np.linalg.norm(prototypes, axis=1, keepdims=True), 1e-12)
    # Back-fit prototype at every sample using correlation with instantaneous topographies
    centered = data - data.mean(axis=0, keepdims=True)
    # Segment using GFP peaks for tractability then forward-fill
    peak_idx = scipy_signal.find_peaks(gfp, distance=max(1, int(sf * 0.02)))[0]
    if len(peak_idx) < 10:
        peak_idx = np.arange(0, data.shape[1], max(1, int(sf * 0.05)))
    peak_topo = centered[:, peak_idx]
    peak_topo = peak_topo / np.maximum(np.linalg.norm(peak_topo, axis=0, keepdims=True), 1e-12)
    corr = prototypes @ peak_topo  # (k, n_peaks)
    labels_at_peaks = np.argmax(corr, axis=0)
    sample_labels = np.repeat(labels_at_peaks,
                              np.diff(np.concatenate([[0], peak_idx, [data.shape[1]]]))[:len(peak_idx)])
    # Coverage, mean duration, transitions
    coverage = {}
    durations = {}
    for s in range(k):
        mask = sample_labels == s
        coverage[f"state_{s+1}"] = float(mask.mean())
        changes = np.diff(np.concatenate([[0], mask.astype(int), [0]]))
        seg_lens = (np.where(changes == -1)[0] - np.where(changes == 1)[0]) / sf
        durations[f"state_{s+1}"] = float(np.mean(seg_lens)) if len(seg_lens) else 0.0
    trans = np.zeros((k, k))
    for a, b in zip(sample_labels[:-1], sample_labels[1:]):
        if a != b:
            trans[a, b] += 1
    row_sums = trans.sum(axis=1, keepdims=True)
    prob = trans / np.maximum(row_sums, 1)
    return {
        "available": True,
        "method": f"k-means (k={k}) on GFP-top-quartile normalized maps; back-fit at GFP peaks",
        "n_channels": n_ch, "n_gfp_peaks": len(peak_idx),
        "prototypes": {f"state_{s+1}": {channel_names[i]: finite(prototypes[s, i])
                                       for i in range(n_ch)} for s in range(k)},
        "coverage": coverage,
        "mean_duration_sec": durations,
        "transition_probabilities": [[finite(v) for v in row] for row in prob],
        "limitations": ["Microstates depend on reference, channel density and clustering seed; "
                        "they are scalp-topography summaries, not source-localized brain states."],
    }


def scalp_topography(
    values: Dict[str, float], channel_names: List[str],
    positions: Dict[str, List[float]], position_source: str,
    grid_size: int = 64,
) -> Dict[str, Any]:
    """2D interpolated scalp map using only verified electrode coordinates.

    Uses inverse-distance-weighted interpolation from 3D spherical coordinates
    projected to the scalp plane (x right, y anterior). No coordinates are invented.
    """
    pts, vals = [], []
    for name in channel_names:
        if name in positions and name in values and values[name] is not None:
            p = np.asarray(positions[name], dtype=float)
            if p.shape == (3,) and np.all(np.isfinite(p)):
                pts.append(p)
                vals.append(float(values[name]))
    if len(pts) < 3:
        return {
            "available": False,
            "reason": f"Topographic interpolation requires ≥3 electrodes with known coordinates "
                      f"(found {len(pts)}; position source: {position_source})",
        }
    pts = np.array(pts)
    vals = np.array(vals)
    # Project unit sphere onto 2D top-down view (x right, y anterior), hide back hemisphere
    x, y = pts[:, 0], pts[:, 1]
    gx = np.linspace(-1.05, 1.05, grid_size)
    gy = np.linspace(-1.05, 1.05, grid_size)
    GX, GY = np.meshgrid(gx, gy)
    radius2 = GX ** 2 + GY ** 2
    grid = np.full((grid_size, grid_size), np.nan)
    flat = np.column_stack([GX.ravel(), GY.ravel()])
    px = np.column_stack([x, y])
    # 3D angular distance on the sphere, using z >= -0.35 (visible upper scalp)
    for idx in range(len(flat)):
        gxp, gyp = flat[idx]
        r2 = gxp * gxp + gyp * gyp
        if r2 > 1.0:
            continue
        gz = np.sqrt(max(0.0, 1.0 - r2))
        g3 = np.array([gxp, gyp, gz])
        cosang = np.clip(pts @ g3, -1.0, 1.0)
        ang = np.arccos(cosang)
        w = 1.0 / np.maximum(ang ** 3, 1e-5)
        grid.ravel()[idx] = float(np.sum(w * vals) / np.sum(w))
    return {
        "available": True,
        "position_source": position_source,
        "electrodes_used": [n for n in channel_names if n in positions][:128],
        "x": [round(float(v), 4) for v in gx.tolist()],
        "y": [round(float(v), 4) for v in gy.tolist()],
        "z": [[finite(v) for v in row] for row in grid],
        "electrode_points": [
            {"name": n, "x": round(float(positions[n][0]), 4),
             "y": round(float(positions[n][1]), 4),
             "value": finite(values.get(n))}
            for n in channel_names if n in positions
        ],
        "note": "Scalp potential/power interpolation only; not an estimate of internal brain activation or source localization.",
    }
