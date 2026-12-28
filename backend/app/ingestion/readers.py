"""Real EEG file readers with unit normalization and metadata extraction.

All readers return signals in microvolts (µV), shape (n_channels, n_samples).
Personally identifying header fields are deliberately discarded.
"""

from __future__ import annotations

import csv
import math
import os
import re
import warnings
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..core.config import (
    ALLOWED_EXTENSIONS, COMPANION_EXTENSIONS, MAX_CHANNELS, MAX_RECORDING_DURATION,
    MAX_SAMPLING_RATE, MAX_TOTAL_SAMPLES, MIN_DURATION_SEC, MIN_SAMPLING_RATE,
    STANDARD_10_20_POS,
)
from ..core.types import EventMarker


class IngestionError(ValueError):
    """Raised when a recording cannot be validly parsed."""


@dataclass
class ParsedRecording:
    data: np.ndarray                          # µV, (channels, samples)
    sampling_rate: float
    channel_names: List[str]
    file_format: str
    channel_types: Optional[List[str]] = None
    channel_units: Optional[List[str]] = None
    positions: Optional[Dict[str, List[float]]] = None
    position_source: str = "none"
    events: List[EventMarker] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)


UNIT_TO_UV = {
    "v": 1e6, "volt": 1e6, "volts": 1e6,
    "mv": 1e3, "millivolt": 1e3, "millivolts": 1e3,
    "uv": 1.0, "µv": 1.0, "μv": 1.0, "microvolt": 1.0, "microvolts": 1.0,
    "nv": 1e-3, "nanovolt": 1e-3,
}


def unit_to_uv(unit: str) -> float:
    key = (unit or "").strip().lower().replace(" ", "")
    if key in UNIT_TO_UV:
        return UNIT_TO_UV[key]
    # Handle unit strings with trailing /something, e.g. "uV"
    m = re.match(r"^([a-zµμ]+)", key)
    if m and m.group(1) in UNIT_TO_UV:
        return UNIT_TO_UV[m.group(1)]
    return 1.0


def canonical_positions(names: List[str]) -> Tuple[Dict[str, List[float]], str]:
    """Return 10-20/10-10 coordinates only for names present in the standard table."""
    pos = {}
    for n in names:
        key = n.strip().upper()
        norm = {"T3": "T7", "T4": "T8", "T5": "P7", "T6": "P8"}.get(key, key)
        if norm in STANDARD_10_20_POS and STANDARD_10_20_POS[norm] is not None:
            pos[n] = list(STANDARD_10_20_POS[norm])
    return pos, ("standard_10_20" if pos else "none")


def validate_recording(data: np.ndarray, sampling_rate: float) -> List[str]:
    """Enforce resource limits and numerical validity. Returns warning messages."""
    warnings_out: List[str] = []
    if data.ndim != 2:
        raise IngestionError("Signal array must be two-dimensional (channels x samples)")
    n_ch, n_samp = data.shape
    if n_ch < 1 or n_samp < 1:
        raise IngestionError("Recording contains no signal data")
    if n_ch > MAX_CHANNELS:
        raise IngestionError(f"Channel count {n_ch} exceeds limit of {MAX_CHANNELS}")
    if not np.isfinite(sampling_rate) or sampling_rate < MIN_SAMPLING_RATE or sampling_rate > MAX_SAMPLING_RATE:
        raise IngestionError(f"Sampling frequency {sampling_rate} Hz outside supported range "
                             f"[{MIN_SAMPLING_RATE}, {MAX_SAMPLING_RATE}] Hz")
    duration = n_samp / sampling_rate
    if duration < MIN_DURATION_SEC:
        raise IngestionError(f"Recording duration {duration:.3f} s is too short "
                             f"(minimum {MIN_DURATION_SEC} s)")
    if duration > MAX_RECORDING_DURATION:
        raise IngestionError(f"Recording duration {duration:.1f} s exceeds configured limit "
                             f"of {MAX_RECORDING_DURATION:.0f} s")
    if n_ch * n_samp > MAX_TOTAL_SAMPLES:
        raise IngestionError(
            f"Recording has {n_ch * n_samp:,} samples, exceeding the configured limit "
            f"of {MAX_TOTAL_SAMPLES:,} samples. Split or downsample the recording."
        )
    finite = np.isfinite(data)
    missing_pct = 100.0 * (1.0 - finite.mean())
    if missing_pct >= 100.0:
        raise IngestionError("Recording contains no finite numerical values")
    if missing_pct > 0:
        warnings_out.append(f"{missing_pct:.2f}% of samples were non-finite and replaced by 0 for storage")
    if np.max(np.abs(data[finite])) > 1e7:
        warnings_out.append("Extreme amplitude values (>1e7 µV) detected; check signal units")
    return warnings_out


def parse_edf_annotations(annotations: Any, sf: float) -> List[EventMarker]:
    """Convert pyedflib annotations or raw EDF+ TAL strings into event markers.

    pyedflib returns a 3-tuple of arrays (onsets, durations, descriptions);
    other readers may return a sequence of ``(onset, duration, description)``
    records or raw EDF+ TAL strings.
    """
    items: Any = annotations or []
    if (isinstance(items, tuple) and len(items) == 3
            and all(isinstance(a, np.ndarray) for a in items)
            and len(items[0]) == len(items[1]) == len(items[2])):
        items = zip(*items)
    events: List[EventMarker] = []
    for ann in items:
        try:
            onset = None
            duration = 0.0
            desc = ""
            if isinstance(ann, (tuple, list)):
                if len(ann) >= 3:
                    onset, duration, desc = ann[0], ann[1], ann[2]
                elif len(ann) == 2:
                    onset, desc = ann[0], ann[1]
            elif isinstance(ann, dict):
                onset = ann.get("onset")
                duration = float(ann.get("duration") or 0.0)
                desc = str(ann.get("description") or "")
            elif isinstance(ann, str):
                # EDF+ TAL: "+onset\x1a\x00duration\x1a\x00description"
                parts = ann.replace("\x00", "").split("\x1a")
                if len(parts) >= 3:
                    onset = float(parts[0].lstrip("+"))
                    duration = float(parts[1] or 0.0)
                    desc = parts[2]
                else:
                    desc = ann
            if onset is None:
                continue
            onset = float(onset)
            duration = float(duration or 0.0)
            desc = str(desc).strip() or "event"
            events.append(EventMarker(
                onset=onset, duration=duration, description=desc,
                sample=int(round(onset * sf)),
            ))
        except (ValueError, TypeError):
            continue
    return events


def read_edf_file(path: str | Path) -> ParsedRecording:
    """Read EDF, EDF+ or BDF using pyedflib (with MNE fallback)."""
    path = str(path)
    sig_name = Path(path).suffix.lower()
    is_bdf = sig_name == ".bdf"
    warn: List[str] = []
    try:
        import pyedflib
        reader = pyedflib.EdfReader(path)
        try:
            n_ch = reader.signals_in_file
            if n_ch < 1:
                raise IngestionError("EDF/BDF file declares zero signals")
            names = [str(s).strip() or f"Channel_{i+1}" for i, s in enumerate(reader.getSignalLabels())]
            sf_list = [float(x) for x in reader.getSampleFrequencies()]
            sf = float(sf_list[0])
            if any(abs(x - sf) > 1e-4 for x in sf_list):
                raise IngestionError("EDF/BDF channels have unequal sampling rates; "
                                     "resample to a uniform rate before import")
            n_samples = min(reader.getNSamples())
            data = np.empty((n_ch, n_samples), dtype=np.float64)
            units = []
            for i in range(n_ch):
                dim = str(reader.getPhysicalDimension(i) or "µV")
                units.append(dim)
                scale = unit_to_uv(dim)
                raw = reader.readSignal(i, 0, n_samples).astype(np.float64)
                # pyedflib applies digital->physical conversion automatically
                data[i] = raw * scale
            start_time = None
            try:
                dt = reader.getStartdatetime()
                start_time = dt.isoformat() if dt else None
            except Exception:
                pass
            filt = None
            try:
                filt = reader.getPrefilter(0)
            except Exception:
                pass
            events: List[EventMarker] = []
            if reader.filetype in (pyedflib.FILETYPE_EDFPLUS, pyedflib.FILETYPE_BDFPLUS):
                try:
                    events = parse_edf_annotations(reader.readAnnotations(), sf)
                except Exception as exc:
                    warn.append(f"Annotation parsing failed: {exc}")
            fmt = "BDF+" if reader.filetype == pyedflib.FILETYPE_BDFPLUS else (
                "BDF" if is_bdf else ("EDF+" if reader.filetype == pyedflib.FILETYPE_EDFPLUS else "EDF")
            )
            meta = {
                "recording_start_time": start_time,
                "existing_filters": str(filt) if filt and str(filt).strip().upper() not in ("HP:DC", "") else None,
                "reference": None,
            }
            pos, pos_src = canonical_positions(names)
            return ParsedRecording(
                data=data, sampling_rate=sf, channel_names=names, file_format=fmt,
                channel_units=units, positions=pos, position_source=pos_src,
                events=events, metadata=meta, warnings=warn,
            )
        finally:
            reader.close()
    except IngestionError:
        raise
    except Exception as exc:
        warnings.warn(f"pyedflib failed: {exc}")
        # MNE fallback (handles EDF/BDF too)
        return read_with_mne(path)


@dataclass
class CsvConfig:
    sampling_rate: Optional[float] = None      # required when no valid time column
    units: str = "µV"                          # V, mV, µV
    time_column: Optional[str] = None          # None = no time column
    channel_columns: Optional[List[str]] = None
    event_column: Optional[str] = None
    delimiter: str = ","
    has_header: bool = True
    skip_rows: int = 0
    decimal: str = "."


def inspect_csv(path: str | Path, delimiter: str = ",", has_header: bool = True) -> Dict[str, Any]:
    """Inspect CSV structure for the configuration UI (no guessing of sf or units)."""
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        sample = [next(f, "") for _ in range(6)]
    rows = [r for r in csv.reader(sample, delimiter=delimiter) if r]
    if not rows:
        raise IngestionError("CSV file is empty")
    headers = rows[0] if has_header else [f"Column_{i+1}" for i in range(len(rows[0]))]
    first_data = rows[1] if has_header and len(rows) > 1 else rows[0]
    numeric_cols = []
    for i, h in enumerate(headers):
        try:
            float(first_data[i].replace(",", "."))
            numeric_cols.append(h)
        except (ValueError, IndexError):
            pass
    inferred_time = None
    for h in headers:
        if h.strip().lower() in ("time", "timestamp", "t", "time_s", "sec", "seconds"):
            inferred_time = h
            break
    return {
        "headers": headers,
        "sample_rows": rows[:4],
        "numeric_columns": numeric_cols,
        "inferred_time_column": inferred_time,
        "suggested_channel_columns": [h for h in numeric_cols if h != inferred_time],
        "row_count_preview": len(rows),
    }


def read_csv_file(path: str | Path, config: Optional[CsvConfig] = None) -> ParsedRecording:
    """Read a configurable CSV recording. Sampling rate and units are explicit."""
    cfg = config or CsvConfig()
    delim = cfg.delimiter if cfg.delimiter else ","
    if len(delim) != 1:
        raise IngestionError("Delimiter must be a single character")
    scale = unit_to_uv(cfg.units)
    if scale not in (1e6, 1e3, 1.0, 1e-3):
        raise IngestionError(f"Unsupported CSV units '{cfg.units}'. Use V, mV, µV or nV.")

    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f, delimiter=delim)
        rows = list(reader)
    rows = [r for r in rows if any(c.strip() for c in r)]
    if cfg.skip_rows:
        rows = rows[cfg.skip_rows:]
    if not rows:
        raise IngestionError("CSV file contains no data rows")

    if cfg.has_header:
        headers = [h.strip() for h in rows[0]]
        data_rows = rows[1:]
    else:
        headers = [f"Channel_{i+1}" for i in range(len(rows[0]))]
        data_rows = rows
    if not data_rows:
        raise IngestionError("CSV file has a header but no data rows")

    def col_idx(name: Optional[str]) -> Optional[int]:
        if name is None:
            return None
        if name in headers:
            return headers.index(name)
        # case-insensitive fallback
        for i, h in enumerate(headers):
            if h.lower() == name.lower():
                return i
        raise IngestionError(f"CSV column '{name}' not found. Available: {headers}")

    time_idx = col_idx(cfg.time_column)
    event_idx = col_idx(cfg.event_column)
    if cfg.channel_columns:
        ch_indices = [col_idx(c) for c in cfg.channel_columns]
        ch_names = list(cfg.channel_columns)
    else:
        ch_indices = [
            i for i in range(len(headers))
            if i not in (time_idx, event_idx) and headers[i] != ""
        ]
        ch_names = [headers[i] for i in ch_indices]
    if not ch_indices:
        raise IngestionError("No EEG channel columns selected")

    n = len(data_rows)
    data = np.full((len(ch_indices), n), np.nan, dtype=np.float64)
    times = np.full(n, np.nan, dtype=np.float64)
    events: List[EventMarker] = []
    dec = cfg.decimal if cfg.decimal in (".", ",") else "."

    def num(s: str) -> float:
        s = s.strip().replace(" ", "")
        if dec == ",":
            s = s.replace(".", "").replace(",", ".")
        return float(s)

    invalid_per_channel = [0] * len(ch_indices)
    for r, row in enumerate(data_rows):
        for j, ci in enumerate(ch_indices):
            cell = row[ci].strip() if ci < len(row) else ""
            if cell not in ("", "NaN", "nan", "NA", "null"):
                try:
                    data[j, r] = num(cell) * scale
                except ValueError:
                    invalid_per_channel[j] += 1
            else:
                invalid_per_channel[j] += 1
        if time_idx is not None and time_idx < len(row):
            try:
                times[r] = num(row[time_idx])
            except ValueError:
                pass
        if event_idx is not None and event_idx < len(row):
            label = row[event_idx].strip()
            if label and label.lower() not in ("0", "none", "nan", "na", ""):
                t = float(times[r]) if time_idx is not None and np.isfinite(times[r]) else (
                    r / cfg.sampling_rate if cfg.sampling_rate else 0.0
                )
                events.append(EventMarker(onset=t, duration=0.0, description=label))

    # Determine sampling rate explicitly — never silently guess from file name
    warn: List[str] = []
    sf = cfg.sampling_rate
    if time_idx is not None:
        valid_t = times[np.isfinite(times)]
        if len(valid_t) >= 3:
            dt = np.diff(valid_t)
            dt = dt[dt > 0]
            if len(dt) > 0:
                median_dt = float(np.median(dt))
                implied_sf = 1.0 / median_dt
                irregular_pct = 100.0 * float(np.mean(np.abs(dt - median_dt) > 0.01 * median_dt))
                if sf is None:
                    sf = implied_sf
                    warn.append(f"Sampling rate derived from median time step ({median_dt:.6f} s) = {sf:.3f} Hz")
                elif abs(sf - implied_sf) / sf > 0.05:
                    warn.append(f"Configured sampling rate {sf:.2f} Hz differs from time column ({implied_sf:.2f} Hz); "
                                "using configured rate")
                if irregular_pct > 5:
                    warn.append(f"{irregular_pct:.1f}% of time steps are irregular")
            else:
                warn.append("Time column is not monotonically increasing")
    if sf is None:
        raise IngestionError("Sampling frequency is required: supply an explicit sampling rate or a valid time column")
    sf = float(sf)

    for j, name in enumerate(ch_names):
        if invalid_per_channel[j] >= n:
            raise IngestionError(f"Channel '{name}' contains no valid numeric samples")

    # Replace non-finite values with 0, explicitly reporting the imputation.
    nonfinite = ~np.isfinite(data)
    n_invalid = int(nonfinite.sum())
    if n_invalid:
        warn.append(
            f"{n_invalid:,} non-numeric or missing CSV values ({100.0 * n_invalid / data.size:.2f}% of samples) "
            "were replaced with 0 µV for storage; interpret affected intervals with caution"
        )
    data[nonfinite] = 0.0
    warn_out = validate_recording(data, sf)
    pos, pos_src = canonical_positions(ch_names)
    return ParsedRecording(
        data=data, sampling_rate=sf, channel_names=ch_names, file_format="CSV",
        channel_units=[cfg.units] * len(ch_names), positions=pos, position_source=pos_src,
        events=events,
        metadata={"reference": None, "existing_filters": None, "recording_start_time": None},
        warnings=warn + warn_out,
    )


def read_with_mne(path: str | Path, companion_paths: Optional[List[str]] = None) -> ParsedRecording:
    """Read FIF, BrainVision, EEGLAB SET, MAT, GDF or EDF via MNE-Python."""
    import mne
    path = Path(path)
    ext = path.suffix.lower()
    warn: List[str] = []
    fname = str(path)
    if ext in (".set", ".vhdr") and companion_paths:
        # MNE locates companions by same stem; ensure they exist alongside main file
        for comp in companion_paths:
            cp = Path(comp)
            target = path.parent / cp.name
            if cp.resolve() != target.resolve():
                try:
                    target.write_bytes(cp.read_bytes())
                except OSError as exc:
                    warn.append(f"Could not stage companion file {cp.name}: {exc}")

    def _try(fn: Callable[..., Any], *args: Any, **kwargs: Any):
        return fn(*args, **kwargs)

    from typing import Callable  # local import to keep module import light
    try:
        if ext in (".fif", ".fif.gz"):
            raw = mne.io.read_raw_fif(fname, preload=True, verbose="ERROR")
        elif ext == ".vhdr":
            raw = mne.io.read_raw_brainvision(fname, preload=True, verbose="ERROR")
        elif ext == ".set":
            raw = mne.io.read_raw_eeglab(fname, preload=True, verbose="ERROR")
        elif ext == ".mat":
            # Validate MAT structure explicitly; do not pretend arbitrary MAT files are EEG
            import scipy.io as sio
            mat = sio.loadmat(fname)
            eeg_keys = [k for k in mat.keys()
                        if not k.startswith("__") and isinstance(mat[k], np.ndarray)
                        and mat[k].ndim >= 2 and np.issubdtype(mat[k].dtype, np.number)
                        and min(mat[k].shape) > 1]
            if not eeg_keys:
                raise IngestionError("MAT file does not contain a recognizable numeric 2D EEG matrix. "
                                     "Export as EDF/CSV or provide channel/time mapping.")
            key = eeg_keys[0]
            arr = np.asarray(mat[key], dtype=np.float64)
            # EEGLAB style (channels x samples) preferred; otherwise (samples x channels)
            if arr.shape[0] > arr.shape[1]:
                arr = arr.T
            sf_candidates = [v for k, v in mat.items() if "srate" in k.lower() or "fs" in k.lower()]
            sf = float(np.asarray(sf_candidates[0]).ravel()[0]) if sf_candidates else None
            if sf is None:
                raise IngestionError("MAT file lacks a sampling rate field (e.g. 'srate' or 'fs'); "
                                     "specify it or export as EDF/CSV")
            names = [f"Ch{i+1}" for i in range(arr.shape[0])]
            warn.append(f"Loaded numeric matrix '{key}' from MAT file; verify channel mapping and units (assumed µV)")
            pos, pos_src = canonical_positions(names)
            return ParsedRecording(
                data=arr, sampling_rate=sf, channel_names=names, file_format="MAT",
                channel_units=["µV"] * len(names), positions=pos, position_source=pos_src,
                warnings=warn,
                metadata={"reference": None, "existing_filters": None, "recording_start_time": None},
            )
        elif ext == ".gdf":
            raw = mne.io.read_raw_gdf(fname, preload=True, verbose="ERROR")
        else:
            raise IngestionError(f"Unsupported extension for MNE reader: {ext}")
    except IngestionError:
        raise
    except Exception as exc:
        raise IngestionError(f"Could not parse {ext} recording with MNE-Python: {exc}")

    # MNE data is in Volts; convert to µV
    data = raw.get_data() * 1e6
    sf = float(raw.info["sfreq"])
    names = list(raw.ch_names)
    types = [raw.get_channel_types()[i] for i in range(len(names))]
    events: List[EventMarker] = []
    try:
        ann = raw.annotations
        if ann is not None and len(ann) > 0:
            events = [
                EventMarker(onset=float(o), duration=float(d), description=str(des),
                            sample=int(round(float(o) * sf)))
                for o, d, des in zip(ann.onset, ann.duration, ann.description)
            ]
        if not events:
            ev, _ = mne.events_from_annotations(raw, verbose="ERROR")
            events = [
                EventMarker(onset=float(s) / sf, duration=0.0, description=f"event_{int(c)}", sample=int(s))
                for s, _, c in ev
            ]
    except Exception:
        pass

    positions: Dict[str, List[float]] = {}
    pos_src = "none"
    canonical, csrc = canonical_positions(names)
    if canonical:
        positions, pos_src = canonical, csrc
    else:
        try:
            montage = raw.get_montage()
            if montage is not None:
                ch_pos = montage.get_positions()["ch_pos"]
                for name in names:
                    if name in ch_pos:
                        v = np.asarray(ch_pos[name], dtype=float)
                        norm = np.linalg.norm(v)
                        if norm > 0:
                            positions[name] = (v / norm).tolist()
                if positions:
                    pos_src = "recording"
        except Exception:
            pass

    fmt_map = {".fif": "FIF", ".fif.gz": "FIF", ".vhdr": "BrainVision",
               ".set": "EEGLAB SET", ".gdf": "GDF"}
    return ParsedRecording(
        data=data, sampling_rate=sf, channel_names=names,
        file_format=fmt_map.get(ext, ext.lstrip(".").upper()),
        channel_types=types, channel_units=["µV"] * len(names),
        positions=positions, position_source=pos_src, events=events,
        metadata={
            "recording_start_time": str(raw.info.get("meas_date")) if raw.info.get("meas_date") else None,
            "existing_filters": None,
            "reference": str(raw.info.get("custom_ref_applied") or None),
        },
        warnings=warn,
    )


def extract_zip(zip_path: str | Path, target_dir: Path) -> List[Path]:
    """Safely extract a ZIP bundle of companion EEG files into target_dir."""
    target_dir.mkdir(parents=True, exist_ok=True)
    extracted: List[Path] = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = Path(info.filename).name
            if not name or name.startswith("."):
                continue
            ext = Path(name).suffix.lower()
            if ext not in ALLOWED_EXTENSIONS and ext not in COMPANION_EXTENSIONS:
                continue
            dest = target_dir / name
            with zf.open(info) as src, open(dest, "wb") as out:
                out.write(src.read())
            extracted.append(dest)
    if not extracted:
        raise IngestionError("ZIP archive contains no supported EEG files")
    return extracted


def read_recording_file(
    path: str | Path,
    csv_config: Optional[CsvConfig] = None,
    companion_paths: Optional[List[str]] = None,
) -> ParsedRecording:
    """Dispatch to the appropriate real reader based on extension and file content."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".zip":
        raise IngestionError("ZIP bundles must be extracted before reading; use the multi-file upload flow")
    if ext in (".edf", ".edf+"):
        parsed = read_edf_file(path)
    elif ext == ".bdf":
        parsed = read_edf_file(path)
    elif ext == ".csv":
        parsed = read_csv_file(path, csv_config)
    elif ext in (".fif", ".fif.gz", ".vhdr", ".set", ".mat", ".gdf"):
        parsed = read_with_mne(path, companion_paths)
    else:
        # Content-based check for EDF/BDF masquerading under another extension
        with open(path, "rb") as f:
            head = f.read(8)
        if head == b"\x1a\x0a" or head == b"EDF+   \x30" or head[:4] == b"EDF+":
            parsed = read_edf_file(path)
        elif ext == ".eeg":
            raise IngestionError(
                "BrainVision .eeg files require the matching .vhdr header (and .vmrk markers, if any). "
                "Upload the .vhdr together with its companion .eeg/.vmrk files."
            )
        else:
            raise IngestionError(f"Unsupported or unrecognized EEG file format: {ext or '(no extension)'}")
    parsed.warnings.extend(validate_recording(parsed.data, parsed.sampling_rate))
    return parsed
