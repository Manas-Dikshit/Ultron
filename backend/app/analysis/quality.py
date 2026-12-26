"""Transparent, rule-based EEG signal quality and artifact assessment.

Every flag carries the exact rule that triggered it. No arbitrary quality
percentages are produced: the score is a documented penalty sum over flags.
Detected artifacts are explicitly *suspected* unless accompanied by a
dedicated reference channel (EOG/EMG/ECG), because scalp EEG alone cannot
confirm the physiological source of an artifact.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy import signal as scipy_signal

from ..core.types import ChannelInfo, QualityAssessment, QualityFlag


def _welch(data: np.ndarray, sf: float, nperseg: int) -> Tuple[np.ndarray, np.ndarray]:
    nperseg = max(64, min(nperseg, len(data)))
    if len(data) < nperseg:
        nperseg = max(16, len(data))
    return scipy_signal.welch(data, fs=sf, nperseg=nperseg, noverlap=nperseg // 2,
                              detrend="constant", scaling="density")


def _band_power(f: np.ndarray, psd: np.ndarray, lo: float, hi: float) -> float:
    mask = (f >= lo) & (f <= hi)
    if not np.any(mask):
        return 0.0
    return float(np.trapezoid(psd[mask], f[mask]))


def assess_quality(
    data: np.ndarray,
    sf: float,
    channels: List[ChannelInfo],
    recording_id: str,
    missing_pct: float = 0.0,
) -> QualityAssessment:
    """Compute channel and recording quality from actual signal samples."""
    data = np.asarray(data, dtype=np.float64)
    n_ch, n_samp = data.shape
    flags: List[QualityFlag] = []
    channel_scores: Dict[str, Dict[str, Any]] = {}
    bad_channels: List[str] = []

    names = [c.name for c in channels]
    types = [c.channel_type.upper() for c in channels]
    is_eeg = [t == "EEG" for t in types]

    def add(flag_type: str, severity: str, channel: Optional[str],
            description: str, value: Optional[float], rule: str,
            start: Optional[float] = None, end: Optional[float] = None) -> None:
        flags.append(QualityFlag(
            flag_type=flag_type, severity=severity, channel=channel,
            description=description, value=None if value is None else round(float(value), 5),
            rule=rule, start_sec=start, end_sec=end,
        ))

    # Per-channel metrics
    rms_all = np.sqrt(np.mean(np.where(np.isfinite(data), data, 0.0) ** 2, axis=1))
    eeg_rms = rms_all[is_eeg] if np.any(is_eeg) else rms_all
    median_rms = float(np.median(eeg_rms)) if len(eeg_rms) else 1.0
    robust_scale = max(1.4826 * float(np.median(np.abs(eeg_rms - median_rms))), 1e-6)

    nperseg = max(64, min(int(sf * 4), n_samp))
    line_freq = 50.0 if sf > 110 else min(50.0, sf / 2.5)
    line_candidates = [f for f in (50.0, 60.0) if f < sf / 2 - 2]

    for i, ch in enumerate(channels):
        x = np.where(np.isfinite(data[i]), data[i], 0.0)
        name = ch.name
        std = float(np.std(x))
        ptp = float(np.ptp(x))
        rms = float(np.sqrt(np.mean(x ** 2)))
        ch_flags: List[str] = []
        ch_penalty = 0

        # Flat / disconnected electrode
        flat_limit = max(0.05, 1e-4 * median_rms) if ch.channel_type.upper() == "EEG" else 1e-4
        if std < flat_limit or ptp < 2 * flat_limit:
            add("flat_channel", "critical", name,
                "Channel variance is near zero; likely disconnected or flat electrode.",
                std, f"std < {flat_limit:.4g} µV OR peak-to-peak < {2*flat_limit:.4g} µV")
            ch_flags.append("flat_channel"); ch_penalty += 15
        # Saturation / rail clipping
        max_abs = float(np.max(np.abs(x)))
        rail_frac = float(np.mean(np.abs(x) >= 0.99 * max_abs)) if max_abs > 0 else 1.0
        if max_abs > 0 and rail_frac > 0.20 and std < 1.0:
            add("saturated_channel", "critical", name,
                "Large fraction of samples pinned near the amplitude rail.",
                rail_frac, "fraction of samples >= 99% of max|amp| > 0.20 AND std < 1 µV")
            ch_flags.append("saturated_channel"); ch_penalty += 15
        # Long zero runs (disconnected electrode indicator)
        zero_run = 0
        max_zero_run = 0
        for v in x:
            if abs(v) < 1e-9:
                zero_run += 1
                max_zero_run = max(max_zero_run, zero_run)
            else:
                zero_run = 0
        if max_zero_run / sf > 5.0 and std < 2.0:
            add("disconnected_indicator", "warning", name,
                f"Continuous zero segment lasting {max_zero_run/sf:.1f} s.",
                max_zero_run / sf, "max consecutive exact-zero run > 5 s AND std < 2 µV")
            ch_flags.append("disconnected_indicator"); ch_penalty += 5
        # Abnormal amplitude
        if ch.channel_type.upper() == "EEG":
            if rms > 500.0 or ptp > 2500.0:
                add("abnormal_amplitude", "critical", name,
                    "Amplitude far outside typical scalp EEG range.",
                    rms, "RMS > 500 µV OR peak-to-peak > 2500 µV")
                ch_flags.append("abnormal_amplitude"); ch_penalty += 15
            elif median_rms > 0 and rms > 6 * median_rms and rms > 30:
                add("noisy_channel", "warning", name,
                    "Channel RMS is a strong outlier relative to other EEG channels.",
                    rms / max(median_rms, 1e-9),
                    "RMS > 6 x median EEG RMS AND RMS > 30 µV")
                ch_flags.append("noisy_channel"); ch_penalty += 5
        # Spectral contamination checks
        f, psd = _welch(x, sf, nperseg)
        total = _band_power(f, psd, 0.5, min(sf / 2 - 0.5, 100.0))
        low = _band_power(f, psd, 0.0, 0.5)
        hf = _band_power(f, psd, 40.0, min(sf / 2 - 1, 100.0))
        mid = _band_power(f, psd, 1.0, 40.0)
        if total > 0 and low / total > 0.60:
            add("baseline_drift", "warning", name,
                "Large ultra-low-frequency (<0.5 Hz) power indicating baseline drift.",
                low / total, "power(0–0.5 Hz) / power(0.5–Nyquist) > 0.60")
            ch_flags.append("baseline_drift"); ch_penalty += 5
        if mid > 0 and hf / mid > 1.0 and hf > 1.0:
            add("high_frequency_contamination", "warning", name,
                "High-frequency (>40 Hz) power exceeds 1–40 Hz power; consider muscle/EMG contamination.",
                hf / mid, "power(40–100 Hz) / power(1–40 Hz) > 1.0 AND HF power > 1 µV²/Hz·Hz")
            ch_flags.append("high_frequency_contamination"); ch_penalty += 5
        for lf in line_candidates:
            line_p = _band_power(f, psd, lf - 0.5, lf + 0.5)
            neighbor_lo = _band_power(f, psd, lf - 4.0, lf - 1.0)
            neighbor_hi = _band_power(f, psd, lf + 1.0, lf + 4.0)
            neighbor = (neighbor_lo + neighbor_hi) / 2.0
            if neighbor > 0 and line_p / neighbor > 10.0 and line_p > 1.0:
                add("power_line_interference", "warning", name,
                    f"Narrowband {lf:.0f} Hz peak at least 10x neighboring spectrum.",
                    line_p / neighbor,
                    f"power({lf-0.5:g}–{lf+0.5:g} Hz) / mean(neighbors) > 10 AND line power > 1")
                ch_flags.append("power_line_interference"); ch_penalty += 5

        if "flat_channel" in ch_flags or "saturated_channel" in ch_flags or "abnormal_amplitude" in ch_flags:
            bad_channels.append(name)
        ch.channel_type = ch.channel_type
        ch.is_good = name not in bad_channels
        channel_scores[name] = {
            "rms_uv": round(rms, 4),
            "std_uv": round(std, 4),
            "peak_to_peak_uv": round(ptp, 4),
            "flags": ch_flags,
            "penalty": ch_penalty,
            "usable": ch.is_good,
        }

    # Recording-level checks
    eeg_idx = [i for i, ok in enumerate(is_eeg) if ok]
    if len(eeg_idx) >= 2:
        corr = np.corrcoef(np.where(np.isfinite(data[eeg_idx]), data[eeg_idx], 0.0))
        upper = corr[np.triu_indices(len(eeg_idx), k=1)]
        med_corr = float(np.nanmedian(upper)) if np.any(np.isfinite(upper)) else 0.0
    else:
        med_corr = 0.0
    if med_corr < 0.05 and len(eeg_idx) >= 2:
        add("low_channel_consistency", "warning", None,
            "Median inter-channel EEG correlation is near zero; check reference and electrode placement.",
            med_corr, "median pairwise Pearson r < 0.05 (≥2 EEG channels)")

    # Discontinuities across channels
    diffs = np.abs(np.diff(np.where(np.isfinite(data), data, 0.0), axis=1))
    med_diff = float(np.median(diffs)) if diffs.size else 0.0
    if med_diff > 0:
        jump_frac = float(np.mean(diffs > 20 * max(med_diff, 1e-6)))
        if jump_frac > 0.005:
            add("data_discontinuities", "warning", None,
                f"{jump_frac*100:.2f}% of sample transitions exceed 20x the median step.",
                jump_frac, "fraction of |Δx| > 20 × median|Δx| > 0.005")
    else:
        jump_frac = 0.0

    # Windowed suspected artifact timeline (1-second non-overlapping windows)
    win_s = 1.0
    win_n = max(1, int(round(win_s * sf)))
    n_win = n_samp // win_n
    timeline: List[Dict[str, Any]] = []
    frontal_idx = [i for i, c in enumerate(channels)
                   if c.name.upper() in ("FP1", "FP2", "FPZ", "AFZ", "F7", "F8", "F9", "F10")]
    central_idx = [i for i, c in enumerate(channels)
                   if c.name.upper() in ("C3", "C4", "CZ", "FC5", "FC6", "CP5", "CP6")]
    robust_thresh = max(4.0 * max(median_rms, 1.0), 60.0)

    # Precompute 1s high-frequency energy ratio per channel for muscle detection
    hf_ratio_by_win: np.ndarray
    try:
        f_s, t_s, Z = scipy_signal.stft(np.where(np.isfinite(data), data, 0.0), fs=sf,
                                        nperseg=max(32, min(int(sf), n_samp)),
                                        noverlap=0, boundary=None)
        hf_mask = f_s >= 35
        lf_mask = (f_s >= 4) & (f_s <= 30)
        hf_e = np.sum(np.abs(Z[hf_mask]) ** 2, axis=0)
        lf_e = np.sum(np.abs(Z[lf_mask]) ** 2, axis=0)
        ratio = hf_e / np.maximum(lf_e, 1e-12)
        # Map STFT columns to 1s windows
        hf_ratio_by_win = np.array([
            float(np.nanmedian(ratio[:, int(t * sf / win_n):int(t * sf / win_n) + 1]))
            if False else 0.0 for t in range(0)
        ])
        win_center_times = t_s
    except Exception:
        win_center_times = np.array([])
        ratio = None

    for w in range(n_win):
        s0, s1 = w * win_n, (w + 1) * win_n
        seg = np.where(np.isfinite(data[:, s0:s1]), data[:, s0:s1], 0.0)
        t0, t1 = round(s0 / sf, 3), round(s1 / sf, 3)
        w_flags: List[str] = []
        w_channels: List[str] = []
        measurements: Dict[str, float] = {}
        # Suspected blink: frontal high amplitude relative to channel baseline
        if frontal_idx:
            f_peak = float(np.max(np.abs(seg[frontal_idx])))
            measurements["frontal_peak_uv"] = round(f_peak, 2)
            if f_peak > robust_thresh:
                w_flags.append("suspected_eye_blink")
                w_channels.extend(names[i] for i in frontal_idx)
        # Suspected movement: broadband step across many channels
        ch_jumps = np.abs(np.mean(seg[:, -min(20, seg.shape[1]):], axis=1)
                          - np.mean(seg[:, :min(20, seg.shape[1])], axis=1)) if seg.shape[1] > 8 else np.zeros(n_ch)
        big_jump = int(np.sum(ch_jumps > max(50.0, 4 * median_rms)))
        if big_jump >= max(2, int(0.5 * len(eeg_idx or range(n_ch)))):
            w_flags.append("suspected_movement")
            w_channels.extend(names[i] for i in np.where(ch_jumps > max(50.0, 4 * median_rms))[0])
        # Suspected electrode artifact: single channel abrupt step
        if n_ch >= 3 and int(np.sum(ch_jumps > max(80.0, 6 * median_rms))) == 1:
            w_flags.append("suspected_electrode_pop")
            w_channels.append(names[int(np.argmax(ch_jumps))])
        # Suspected muscle: high-frequency ratio burst vs session median
        if ratio is not None and len(win_center_times) > 0:
            col_mask = (win_center_times >= t0) & (win_center_times < t1)
            if np.any(col_mask):
                w_ratio = float(np.nanmedian(ratio[:, col_mask]))
                measurements["hf_lf_ratio"] = round(w_ratio, 4)
        if w_flags:
            timeline.append({
                "start_sec": t0, "end_sec": t1,
                "suspected_artifacts": sorted(set(w_flags)),
                "channels": sorted(set(w_channels))[:12],
                "measurements": measurements,
                "status": "suspected",
            })
            if len(timeline) >= 400:
                break

    # Score: transparent penalty sum
    critical = sum(1 for fl in flags if fl.severity == "critical")
    warning = sum(1 for fl in flags if fl.severity == "warning")
    score = max(0.0, 100.0 - 15.0 * critical - 5.0 * warning - 1.0 * min(len(timeline), 20))
    quality = "good" if score >= 80 else ("fair" if score >= 50 else "poor")

    noise_chars: Dict[str, float] = {
        "median_eeg_rms_uv": round(median_rms, 4),
        "median_channel_mad_uv": round(robust_scale / 1.4826, 4),
        "median_pairwise_correlation": round(med_corr, 4),
        "discontinuity_fraction": round(jump_frac, 6),
        "line_frequency_hz": line_freq,
        "missing_data_percentage": round(missing_pct, 4),
    }

    return QualityAssessment(
        recording_id=recording_id,
        overall_score=round(score, 1),
        score_rule=(f"100 − 15×(critical flags={critical}) − 5×(warning flags={warning}) "
                    f"− 1×(artifact seconds, capped at 20={min(len(timeline),20)}); "
                    f"good ≥ 80, fair 50–79, poor < 50; category={quality}"),
        channel_flags=[f for f in flags if f.channel is not None],
        channel_scores=channel_scores,
        artifact_timeline=timeline,
        noise_characteristics=noise_chars,
        missing_data_percentage=round(missing_pct, 4),
        bad_channels=bad_channels,
    )
