"""Generate clearly labelled *synthetic* EEG sample files for testing and demos.

Usage (from repository root):
    python benchmarks/generate_samples.py
    python benchmarks/generate_samples.py --out-dir data/samples --duration 60 --sf 256

The waveforms are constructed from known sinusoids, line interference, blink-like
transients, and Gaussian noise. They are NOT human recordings and must never be
interpreted as clinical or research findings about a real person.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import STANDARD_10_20_POS  # noqa: E402

CHANNELS = ["Fp1", "Fp2", "C3", "C4", "Fz", "Cz", "O1", "O2"]


def synth_eeg(sf: float, duration: float, seed: int = 42):
    """Return (channels x samples) float64 µV array and event markers (onset, label)."""
    rng = np.random.default_rng(seed)
    n = int(round(sf * duration))
    t = np.arange(n, dtype=np.float64) / sf
    data = np.zeros((len(CHANNELS), n), dtype=np.float64)

    # Regionally weighted alpha (occipital dominant), frontal theta, diffuse beta.
    alpha = np.sin(2 * np.pi * 10.0 * t) * (1.0 + 0.15 * np.sin(2 * np.pi * 0.2 * t))
    theta = np.sin(2 * np.pi * 6.0 * t + 0.5)
    beta = np.sin(2 * np.pi * 21.0 * t + 1.1)
    line = np.sin(2 * np.pi * 50.0 * t)

    weights = {
        "Fp1": (2.0, 9.0, 1.5), "Fp2": (2.0, 8.5, 1.5),
        "Fz": (3.5, 6.5, 2.0), "Cz": (5.0, 4.5, 2.5),
        "C3": (5.0, 4.0, 2.5), "C4": (5.0, 4.0, 2.5),
        "O1": (14.0, 2.0, 1.5), "O2": (13.0, 2.0, 1.5),
    }
    for i, name in enumerate(CHANNELS):
        wa, wt, wb = weights[name]
        data[i] = wa * alpha + wt * theta + wb * beta + 0.8 * line + rng.normal(0, 1.5, n)

    # Blink-like slow large-amplitude transients on frontal channels only.
    for onset in np.arange(7.0, duration - 2.0, 11.0):
        idx = (t >= onset) & (t < onset + 0.4)
        blink = 45.0 * np.sin(np.pi * (t[idx] - onset) / 0.4) ** 2
        data[0, idx] += blink
        data[1, idx] += 0.9 * blink
        data[4, idx] += 0.2 * blink

    events = [(float(o), f"stim_{k:02d}") for k, o in enumerate(np.arange(5.0, duration - 2.0, 15.0), 1)]
    return data, events


def write_edf_plus(path: Path, data: np.ndarray, sf: float, events: List[tuple]):
    import pyedflib

    writer = pyedflib.EdfWriter(str(path), len(CHANNELS), file_type=pyedflib.FILETYPE_EDFPLUS)
    headers = [{
        "label": name,
        "dimension": "uV",
        "sample_frequency": sf,
        "physical_min": -200.0,
        "physical_max": 200.0,
        "digital_min": -32768,
        "digital_max": 32767,
        "prefilter": "HP:0.5Hz LP:70Hz",
    } for name in CHANNELS]
    writer.setSignalHeaders(headers)
    writer.set_number_of_annotation_signals(1)
    # EDF datarecords are 1 second each; require integer sf and duration.
    sec = int(data.shape[1] // sf)
    for s in range(sec):
        for i in range(len(CHANNELS)):
            writer.writePhysicalSamples(data[i, s * int(sf):(s + 1) * int(sf)])
    for onset, label in events:
        writer.writeAnnotation(onset, 0.1, label)
    writer.close()


def write_csv(path: Path, data: np.ndarray, sf: float, events: List[tuple]):
    n = data.shape[1]
    t = np.arange(n, dtype=np.float64) / sf
    event_at = np.full(n, "", dtype=object)
    for onset, label in events:
        k = int(round(onset * sf))
        if 0 <= k < n:
            event_at[k] = label
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time_s", *CHANNELS, "event"])
        for r in range(n):
            w.writerow([f"{t[r]:.5f}", *(f"{data[i, r]:.3f}" for i in range(len(CHANNELS))), event_at[r]])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "data" / "samples")
    ap.add_argument("--duration", type=float, default=60.0)
    ap.add_argument("--sf", type=float, default=256.0)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    if int(args.sf) != args.sf or int(args.duration) != args.duration:
        ap.error("EDF+ generation requires integer sampling rate and whole-second duration")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    data, events = synth_eeg(args.sf, args.duration, args.seed)
    edf = args.out_dir / "synthetic_10_20.edf"
    csv_path = args.out_dir / "synthetic_10_20.csv"
    write_edf_plus(edf, data, args.sf, events)
    write_csv(csv_path, data, args.sf, events)
    print(f"Generated SYNTHETIC test recordings (not human EEG):")
    print(f"  {edf}  ({edf.stat().st_size:,} bytes, {len(events)} EDF+ annotations)")
    print(f"  {csv_path}  ({csv_path.stat().st_size:,} bytes, {len(events)} event markers)")
    print(f"  channels: {', '.join(CHANNELS)}; sf={args.sf:g} Hz; duration={args.duration:g} s")
    print(f"  known components: 10 Hz alpha (occipital weighted), 6 Hz theta (frontal), "
          "21 Hz beta, 50 Hz line interference, frontal blink-like transients, Gaussian noise")
    missing_10_20 = [c for c in CHANNELS if c not in STANDARD_10_20_POS]
    if missing_10_20:
        print(f"  WARNING: no standard 10-20 position for {missing_10_20}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
