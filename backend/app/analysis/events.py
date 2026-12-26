"""Event-related potential (ERP) analysis from event markers."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
from scipy import signal as scipy_signal
from scipy import stats as scipy_stats

from ..core.types import EventMarker
from .spectral import finite


def events_timeline(events: List[EventMarker], duration: float) -> Dict[str, Any]:
    labels: Dict[str, int] = {}
    for e in events:
        labels[e.description] = labels.get(e.description, 0) + 1
    return {
        "count": len(events),
        "duration_sec": duration,
        "labels": labels,
        "events": [
            {"onset_sec": e.onset, "duration_sec": e.duration,
             "description": e.description, "sample": e.sample}
            for e in events
        ],
        "available": len(events) > 0,
        "reason": None if events else "Event-related analysis requires event markers in the recording "
                                    "or an imported event annotation file (CSV: onset, description).",
    }


def analyze_erp(
    data: np.ndarray, sf: float, channel_names: List[str],
    events: List[EventMarker],
    t_pre: float = -0.2, t_post: float = 0.8,
    baseline: Optional[List[float]] = None,
    rejection_threshold_uv: Optional[float] = 150.0,
    event_label: Optional[str] = None,
    channels: Optional[List[str]] = None,
    ci_confidence: float = 0.95,
) -> Dict[str, Any]:
    if not events:
        return {
            "available": False,
            "reason": "Event-related analysis requires event markers; none were found in this recording.",
        }
    selected = [e for e in events if not event_label or e.description == event_label]
    if not selected:
        return {"available": False, "reason": f"No events with label '{event_label}'"}
    idxs = [channel_names.index(c) for c in channels if c in channel_names] if channels else list(range(len(channel_names)))
    if not idxs:
        raise ValueError("No valid channels selected for ERP")
    t_pre, t_post = float(t_pre), float(t_post)
    if t_pre >= t_post:
        raise ValueError("t_pre must be less than t_post")
    baseline = baseline or [t_pre, 0.0]
    s_pre = int(round(abs(t_pre) * sf))
    s_post = int(round(t_post * sf))
    epoch_len = s_pre + s_post
    if epoch_len < 8:
        raise ValueError("ERP epoch window is too short")
    times = (np.arange(epoch_len) - s_pre) / sf
    bmask = (times >= baseline[0]) & (times <= baseline[1])
    if not np.any(bmask):
        raise ValueError("Baseline interval does not overlap the epoch window")

    epochs_by_channel: Dict[str, Dict[str, Any]] = {}
    for ch in idxs:
        name = channel_names[ch]
        trials = []
        rejected = []
        for ev in selected:
            center = ev.sample if ev.sample is not None else int(round(ev.onset * sf))
            s0, s1 = center - s_pre, center + s_post
            if s0 < 0 or s1 > data.shape[1]:
                continue
            seg = np.asarray(data[ch, s0:s1], dtype=np.float64)
            if not np.all(np.isfinite(seg)):
                rejected.append({"onset_sec": ev.onset, "reason": "non-finite samples"})
                continue
            seg = seg - np.mean(seg[bmask])
            if rejection_threshold_uv and np.max(np.abs(seg)) > rejection_threshold_uv:
                rejected.append({"onset_sec": ev.onset, "reason": f"peak > {rejection_threshold_uv} µV"})
                continue
            trials.append(seg)
        if not trials:
            epochs_by_channel[name] = {
                "available": False, "reason": "No complete trials passed epoch and rejection criteria",
                "n_trials": 0, "rejected": rejected,
            }
            continue
        arr = np.array(trials)
        mean = np.mean(arr, axis=0)
        sem = np.std(arr, axis=0, ddof=1) / np.sqrt(len(arr))
        tcrit = float(scipy_stats.t.ppf(0.5 + ci_confidence / 2, df=len(arr) - 1)) if len(arr) > 1 else 0.0
        ci_low, ci_high = mean - tcrit * sem, mean + tcrit * sem
        # Peak in post-stimulus window
        post = times >= 0
        peak_idx = int(np.where(post)[0][np.argmax(np.abs(mean[post]))]) if np.any(post) else int(np.argmax(np.abs(mean)))
        epochs_by_channel[name] = {
            "available": True,
            "n_trials": len(arr),
            "rejected_trials": len(rejected),
            "rejection_details": rejected[:50],
            "times_sec": [finite(t) for t in times],
            "mean_uv": [finite(v) for v in mean],
            "ci_low_uv": [finite(v) for v in ci_low],
            "ci_high_uv": [finite(v) for v in ci_high],
            "std_uv": [finite(v) for v in np.std(arr, axis=0, ddof=1)],
            "individual_trials_uv": [[finite(v) for v in t] for t in arr[:40]],
            "peak_amplitude_uv": finite(mean[peak_idx]),
            "peak_latency_sec": finite(times[peak_idx]),
            "baseline_sec": list(baseline),
        }

    return {
        "available": any(v.get("available") for v in epochs_by_channel.values()),
        "event_label": event_label,
        "event_labels_available": sorted({e.description for e in events}),
        "t_pre_sec": t_pre, "t_post_sec": t_post,
        "rejection_threshold_uv": rejection_threshold_uv,
        "ci_confidence": ci_confidence,
        "method": "Trial epochs baseline-corrected by baseline mean; trial-level mean ± t-based CI across trials",
        "channels": epochs_by_channel,
        "limitations": [
            "CIs reflect across-trial variability, not population-level uncertainty.",
            "Averaging suppresses activity not time-locked to the event markers.",
        ],
    }
