"""Configurable, reproducible EEG preprocessing on real signal arrays.

The raw recording is never modified in place. Every step validates its
parameters against the current sampling rate and Nyquist frequency before
execution, and records a complete history (algorithm, parameters, order,
software versions, excluded channels, rejected segments).
"""

from __future__ import annotations

import platform
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy import signal as scipy_signal

import mne
import scipy
import sklearn

from ..core.config import ULTRON_VERSION
from ..core.types import ProcessingStep, PreprocessingConfig


def _software_versions() -> Dict[str, str]:
    return {
        "ultron": ULTRON_VERSION,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "mne": mne.__version__,
        "python": platform.python_version(),
    }


class PreprocessingEngine:
    """Applies a configured sequence of processing steps to (channels, samples) data."""

    def __init__(
        self,
        signal_data: np.ndarray,
        sampling_rate: float,
        config: Optional[PreprocessingConfig] = None,
        channel_names: Optional[List[str]] = None,
    ):
        self.original_data = np.asarray(signal_data, dtype=np.float64).copy()
        self.current_data = self.original_data.copy()
        self.sampling_rate = float(sampling_rate)
        self.n_channels, self.n_samples = self.current_data.shape
        self.channel_names = list(channel_names or [f"Channel_{i+1}" for i in range(self.n_channels)])
        self.config = config or PreprocessingConfig()
        self.applied_steps: List[ProcessingStep] = []
        self.processing_history: List[Dict[str, Any]] = []
        self.rejected_segments: List[Dict[str, Any]] = []
        self.excluded_channels: List[str] = []
        self._ica: Optional[Dict[str, Any]] = None

    def apply_pipeline(self) -> np.ndarray:
        for order, step in enumerate(self.config.steps):
            step.order = order
            self._apply_step(step)
        return self.current_data

    def _apply_step(self, step: ProcessingStep) -> None:
        params = dict(step.parameters or {})
        if not step.applied:
            self.applied_steps.append(step)
            self.processing_history.append({
                "order": step.order, "step_type": step.step_type,
                "parameters": params, "applied": False,
                "software": _software_versions(),
            })
            return
        handler = getattr(self, f"_step_{step.step_type}", None)
        if handler is None:
            raise ValueError(f"Unsupported preprocessing step '{step.step_type}'")
        before = (self.n_channels, self.n_samples, self.sampling_rate)
        handler(params)
        self.applied_steps.append(step)
        self.processing_history.append({
            "order": step.order,
            "step_type": step.step_type,
            "algorithm": self._algorithm_name(step.step_type),
            "parameters": params,
            "applied": True,
            "shape_before": before,
            "shape_after": (self.n_channels, self.n_samples, self.sampling_rate),
            "software": _software_versions(),
        })

    @staticmethod
    def _algorithm_name(step_type: str) -> str:
        return {
            "dc_removal": "per-channel mean subtraction",
            "detrend": "scipy.signal.detrend polynomial least squares",
            "highpass": "Butterworth SOS zero-phase (sosfiltfilt)",
            "lowpass": "Butterworth SOS zero-phase (sosfiltfilt)",
            "bandpass": "Butterworth SOS zero-phase (sosfiltfilt)",
            "notch": "Butterworth band-stop SOS zero-phase",
            "resample": "scipy.signal.resample_poly with FIR anti-aliasing",
            "channel_selection": "channel index subset",
            "bad_channel_exclusion": "explicit bad-channel removal",
            "average_reference": "common average reference (CAR)",
            "reference_channel": "subtraction of selected reference / linked mastoids",
            "baseline_correction": "subtraction of mean in specified baseline interval",
            "ica_exclusion": "FastICA component rejection and back-projection",
            "artifact_rejection": "threshold-based segment masking/removal",
        }.get(step_type, step_type)

    def _validate_freq(self, freq: float, name: str, low: bool = False) -> float:
        nyq = self.sampling_rate / 2.0
        try:
            f = float(freq)
        except (TypeError, ValueError):
            raise ValueError(f"Parameter '{name}' must be numeric")
        if not np.isfinite(f) or f <= 0:
            raise ValueError(f"Parameter '{name}' must be positive and finite")
        if f >= nyq:
            raise ValueError(f"Parameter '{name}' ({f:g} Hz) must be below Nyquist ({nyq:g} Hz)")
        return f

    def _sosfiltfilt(self, sos: np.ndarray, data: np.ndarray) -> np.ndarray:
        padlen = min(3 * (2 * len(sos) + 1), self.n_samples - 1)
        if padlen < 1:
            raise ValueError("Recording too short for zero-phase filtering")
        return scipy_signal.sosfiltfilt(sos, data, axis=1, padlen=padlen)

    def _step_dc_removal(self, params: Dict[str, Any]) -> None:
        self.current_data = self.current_data - np.mean(self.current_data, axis=1, keepdims=True)

    def _step_detrend(self, params: Dict[str, Any]) -> None:
        order = int(params.get("order", 1))
        if order < 0 or order > 3:
            raise ValueError("detrend order must be between 0 and 3")
        self.current_data = scipy_signal.detrend(self.current_data, type="linear" if order == 1 else "constant",
                                                 axis=1) if order <= 1 else np.array([
            scipy_signal.detrend(ch, type="polynomial", order=order) for ch in self.current_data
        ])

    def _step_highpass(self, params: Dict[str, Any]) -> None:
        cut = self._validate_freq(params.get("lowcut", 0.5), "lowcut")
        order = int(params.get("order", 4))
        if not 1 <= order <= 8:
            raise ValueError("Filter order must be between 1 and 8")
        sos = scipy_signal.butter(order, cut, btype="highpass", fs=self.sampling_rate, output="sos")
        self.current_data = self._sosfiltfilt(sos, self.current_data)

    def _step_lowpass(self, params: Dict[str, Any]) -> None:
        cut = self._validate_freq(params.get("highcut", 40.0), "highcut")
        order = int(params.get("order", 4))
        if not 1 <= order <= 8:
            raise ValueError("Filter order must be between 1 and 8")
        sos = scipy_signal.butter(order, cut, btype="lowpass", fs=self.sampling_rate, output="sos")
        self.current_data = self._sosfiltfilt(sos, self.current_data)

    def _step_bandpass(self, params: Dict[str, Any]) -> None:
        low = self._validate_freq(params.get("lowcut", 1.0), "lowcut")
        high = self._validate_freq(params.get("highcut", 40.0), "highcut")
        if low >= high:
            raise ValueError("bandpass lowcut must be less than highcut")
        order = int(params.get("order", 4))
        if not 1 <= order <= 8:
            raise ValueError("Filter order must be between 1 and 8")
        sos = scipy_signal.butter(order, [low, high], btype="bandpass", fs=self.sampling_rate, output="sos")
        self.current_data = self._sosfiltfilt(sos, self.current_data)

    def _step_notch(self, params: Dict[str, Any]) -> None:
        freq = self._validate_freq(params.get("frequency", 50.0), "frequency")
        bw = float(params.get("bandwidth", 2.0))
        if bw <= 0 or freq - bw / 2 <= 0 or freq + bw / 2 >= self.sampling_rate / 2:
            raise ValueError(f"Notch bandwidth {bw} Hz around {freq} Hz is invalid for fs={self.sampling_rate} Hz")
        order = int(params.get("order", 4))
        sos = scipy_signal.butter(order, [freq - bw / 2, freq + bw / 2],
                                  btype="bandstop", fs=self.sampling_rate, output="sos")
        self.current_data = self._sosfiltfilt(sos, self.current_data)

    def _step_resample(self, params: Dict[str, Any]) -> None:
        new_sr = float(params.get("new_sampling_rate", self.sampling_rate))
        if new_sr <= 0 or new_sr > 20000:
            raise ValueError("new_sampling_rate must be in (0, 20000] Hz")
        if abs(new_sr - self.sampling_rate) < 1e-9:
            return
        from math import gcd
        old_int = int(round(self.sampling_rate * 1000))
        new_int = int(round(new_sr * 1000))
        g = gcd(old_int, new_int)
        up, down = new_int // g, old_int // g
        if up > 1000 or down > 1000:
            # Use Fourier resampling with explicit anti-alias low-pass
            nyq_new = min(new_sr / 2 * 0.95, self.sampling_rate / 2 * 0.95)
            sos = scipy_signal.butter(8, nyq_new, btype="lowpass", fs=self.sampling_rate, output="sos")
            self.current_data = self._sosfiltfilt(sos, self.current_data)
            n_new = max(1, int(round(self.n_samples * new_sr / self.sampling_rate)))
            self.current_data = scipy_signal.resample(self.current_data, n_new, axis=1)
        else:
            self.current_data = scipy_signal.resample_poly(self.current_data, up, down, axis=1)
        self.sampling_rate = new_sr
        self.n_samples = self.current_data.shape[1]

    def _select_by_names(self, names: List[str]) -> None:
        if not names:
            return
        idx = []
        for n in names:
            if n in self.channel_names:
                idx.append(self.channel_names.index(n))
        if not idx:
            raise ValueError("None of the requested channels exist in the recording")
        self.current_data = self.current_data[idx]
        self.channel_names = [self.channel_names[i] for i in idx]
        self.n_channels = len(idx)

    def _step_channel_selection(self, params: Dict[str, Any]) -> None:
        self._select_by_names(list(params.get("channel_names", [])))

    def _step_bad_channel_exclusion(self, params: Dict[str, Any]) -> None:
        bad = params.get("channel_names") or params.get("bad_channels") or []
        to_remove = [n for n in bad if n in self.channel_names]
        self.excluded_channels.extend(to_remove)
        keep = [i for i, n in enumerate(self.channel_names) if n not in to_remove]
        if len(keep) < 1:
            raise ValueError("Cannot exclude all channels")
        self.current_data = self.current_data[keep]
        self.channel_names = [self.channel_names[i] for i in keep]
        self.n_channels = len(keep)

    def _step_average_reference(self, params: Dict[str, Any]) -> None:
        if self.n_channels < 2:
            raise ValueError("Common average reference requires at least 2 channels")
        self.current_data = self.current_data - np.mean(self.current_data, axis=0, keepdims=True)

    def _step_reference_channel(self, params: Dict[str, Any]) -> None:
        refs = params.get("reference_channels") or []
        if isinstance(refs, str):
            refs = [refs]
        if not refs:
            raise ValueError("reference_channels must be specified")
        idx = []
        for r in refs:
            if r not in self.channel_names:
                raise ValueError(f"Reference channel '{r}' not found")
            idx.append(self.channel_names.index(r))
        ref_sig = np.mean(self.current_data[idx], axis=0, keepdims=True)
        self.current_data = self.current_data - ref_sig
        if params.get("drop_reference_channels", False):
            keep = [i for i in range(self.n_channels) if i not in idx]
            if not keep:
                raise ValueError("Cannot drop all reference channels")
            self.current_data = self.current_data[keep]
            self.channel_names = [self.channel_names[i] for i in keep]
            self.n_channels = len(keep)

    def _step_baseline_correction(self, params: Dict[str, Any]) -> None:
        window = params.get("baseline_window")
        if not window or len(window) != 2:
            raise ValueError("baseline_correction requires baseline_window [start_sec, end_sec]")
        s0 = max(0, min(self.n_samples - 1, int(round(float(window[0]) * self.sampling_rate))))
        s1 = max(s0 + 1, min(self.n_samples, int(round(float(window[1]) * self.sampling_rate))))
        self.current_data = self.current_data - np.mean(self.current_data[:, s0:s1], axis=1, keepdims=True)

    def _step_artifact_rejection(self, params: Dict[str, Any]) -> None:
        """Flag and optionally remove threshold-exceeding 1-second segments."""
        threshold = float(params.get("threshold_uv", 200.0))
        if threshold <= 0:
            raise ValueError("threshold_uv must be positive")
        win = max(1, int(round(float(params.get("window_sec", 1.0)) * self.sampling_rate)))
        n_win = self.n_samples // win
        bad = []
        for w in range(n_win):
            seg = self.current_data[:, w * win:(w + 1) * win]
            peak = float(np.max(np.abs(seg)))
            if peak > threshold:
                bad.append({
                    "start_sec": round(w * win / self.sampling_rate, 3),
                    "end_sec": round((w + 1) * win / self.sampling_rate, 3),
                    "peak_uv": round(peak, 2),
                    "rule": f"max|amp| > {threshold} µV in {win/self.sampling_rate:g} s window",
                })
        self.rejected_segments.extend(bad)
        if params.get("remove_segments", False) and bad:
            bad_idx = set()
            for b in bad:
                s0 = int(round(b["start_sec"] * self.sampling_rate))
                s1 = int(round(b["end_sec"] * self.sampling_rate))
                bad_idx.update(range(s0, min(s1, self.n_samples)))
            keep = np.array([i for i in range(self.n_samples) if i not in bad_idx])
            if len(keep) < self.sampling_rate * 0.5:
                raise ValueError("Artifact rejection would remove nearly the entire recording")
            self.current_data = self.current_data[:, keep]
            self.n_samples = len(keep)

    def compute_ica(self, n_components: Optional[int] = None, random_state: int = 42) -> Dict[str, Any]:
        """Decompose current data via FastICA for user-controlled component inspection.

        Does NOT classify components as artifacts. The user selects components to exclude.
        """
        from sklearn.decomposition import FastICA
        if self.n_channels < 3:
            raise ValueError("ICA requires at least 3 channels")
        max_comp = min(self.n_channels, 20, self.n_samples // 10)
        n_comp = int(n_components or max_comp)
        n_comp = max(2, min(n_comp, max_comp))
        # Subsample for tractable decomposition on long recordings
        max_samples = 20000
        step = max(1, self.n_samples // max_samples)
        X = self.current_data[:, ::step].T  # (samples, channels)
        X = X - X.mean(axis=0)
        ica = FastICA(n_components=n_comp, random_state=random_state, max_iter=500, tol=1e-4)
        sources = ica.fit_transform(X).T              # (components, samples_sub)
        # Recover the mixing matrix from the actual decomposed sources via least
        # squares. sklearn >= 1.8 does not expose FastICA.mixing_matrix_, and this
        # fit stays consistent with whitening and with source-space reconstruction.
        mixing = np.linalg.lstsq(sources.T, X, rcond=None)[0].T  # (channels, components)
        # Topography = columns of mixing matrix normalized
        topographies = mixing / np.maximum(np.linalg.norm(mixing, axis=0, keepdims=True), 1e-12)
        variances = np.var(sources, axis=1)
        self._ica = {
            "n_components": n_comp,
            "sources": sources,
            "mixing": mixing,
            "topographies": topographies,
            "variances": variances,
            "sample_step": step,
            "channel_names": list(self.channel_names),
        }
        return {
            "n_components": n_comp,
            "sample_step": step,
            "channel_names": list(self.channel_names),
            "components": [
                {
                    "index": i,
                    "variance": round(float(variances[i]), 4),
                    "topography": [round(float(v), 5) for v in topographies[:, i]],
                    "timeseries": [round(float(v), 4) for v in sources[i, :min(len(sources[i]), 400)]],
                    "timeseries_stride": step,
                }
                for i in range(n_comp)
            ],
            "note": ("ICA components are mathematical decompositions. Do not assume a component is "
                     "artifactual without inspecting topography, spectrum and time course."),
        }

    def _step_ica_exclusion(self, params: Dict[str, Any]) -> None:
        exclude = [int(i) for i in params.get("exclude_components", [])]
        if not exclude:
            return
        if self._ica is None:
            self.compute_ica()
        assert self._ica is not None
        n_comp = self._ica["n_components"]
        if any(i < 0 or i >= n_comp for i in exclude):
            raise ValueError(f"ICA component index out of range [0, {n_comp-1}]")
        keep = [i for i in range(n_comp) if i not in exclude]
        if not keep:
            raise ValueError("Cannot exclude all ICA components")
        # Reconstruct full-resolution signals by interpolating excluded source time courses
        X_sub = self._ica["sources"][keep].T
        n_sub = X_sub.shape[0]
        full_sources = np.array([
            np.interp(np.linspace(0, n_sub - 1, self.n_samples), np.arange(n_sub), X_sub[:, k])
            for k in range(len(keep))
        ]).T
        self.current_data = full_sources @ self._ica["mixing"][:, keep].T
