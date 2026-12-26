"""Frequency-domain and time-frequency analysis of EEG signals (µV)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy import signal as scipy_signal
import pywt

from ..core.config import FREQUENCY_BANDS


def finite(value: Any) -> Any:
    """Convert numpy scalars / non-finite numbers to JSON-safe values."""
    if isinstance(value, (np.floating, np.integer)):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value


def _safe_list(arr: np.ndarray, max_len: Optional[int] = None) -> List[Any]:
    arr = np.asarray(arr)
    if max_len and len(arr) > max_len:
        idx = np.linspace(0, len(arr) - 1, max_len).astype(int)
        arr = arr[idx]
    return [finite(v) for v in arr.tolist()]


def band_power(f: np.ndarray, psd: np.ndarray, low: float, high: float) -> float:
    """Integral of PSD over [low, high] Hz (µV² when PSD is µV²/Hz)."""
    if high <= low or len(f) < 2:
        return 0.0
    mask = (f >= low) & (f <= high)
    if np.count_nonzero(mask) < 2:
        return 0.0
    ff, pp = f[mask], psd[mask]
    return float(np.trapezoid(pp, ff))


class FrequencyAnalysis:
    """FFT, Welch PSD, band-power and spectral-shape metrics."""

    def __init__(self, signal_data: np.ndarray, sampling_rate: float):
        self.signal_data = np.asarray(signal_data, dtype=np.float64)
        self.sampling_rate = float(sampling_rate)
        self.n_channels, self.n_samples = self.signal_data.shape
        self.nyquist = self.sampling_rate / 2.0

    def compute_fft(self, channel_idx: int = 0, detrend: bool = True) -> Tuple[np.ndarray, np.ndarray]:
        x = self.signal_data[channel_idx]
        if detrend:
            x = scipy_signal.detrend(x)
        n = len(x)
        spec = np.fft.rfft(x)
        freqs = np.fft.rfftfreq(n, 1.0 / self.sampling_rate)
        magnitude = 2.0 * np.abs(spec) / n
        magnitude[0] /= 2.0
        if n % 2 == 0:
            magnitude[-1] /= 2.0
        return freqs, magnitude

    def compute_psd_welch(
        self,
        channel_idx: int = 0,
        nperseg: Optional[int] = None,
        window: str = "hann",
    ) -> Tuple[np.ndarray, np.ndarray]:
        x = scipy_signal.detrend(self.signal_data[channel_idx])
        if nperseg is None:
            # Target ~0.25 Hz resolution, at most 8 segments worth
            nperseg = int(min(len(x), max(256, round(self.sampling_rate * 4))))
        nperseg = max(32, min(int(nperseg), len(x)))
        f, psd = scipy_signal.welch(
            x, fs=self.sampling_rate, window=window, nperseg=nperseg,
            noverlap=nperseg // 2, detrend="constant", scaling="density",
        )
        return f, psd

    def compute_band_power(
        self, frequencies: np.ndarray, psd: np.ndarray,
        band: Tuple[float, float], relative: bool = False,
    ) -> float:
        lo, hi = band
        if lo >= self.nyquist or hi <= 0:
            return 0.0
        lo = max(lo, 0.1)
        hi = min(hi, self.nyquist - 1e-6)
        bp = band_power(frequencies, psd, lo, hi)
        if relative:
            total = band_power(frequencies, psd, max(0.5, frequencies[0]), self.nyquist - 1e-6)
            return bp / total if total > 0 else 0.0
        return bp

    def compute_all_band_powers(
        self, frequencies: np.ndarray, psd: np.ndarray,
        bands: Optional[Dict[str, Tuple[float, float]]] = None,
    ) -> Dict[str, float]:
        bands = bands or FREQUENCY_BANDS
        result: Dict[str, float] = {}
        total = 0.0
        for name, (lo, hi) in bands.items():
            bp = self.compute_band_power(frequencies, psd, (lo, hi))
            result[name] = bp
            total += bp
        for name in list(result):
            result[f"{name}_relative"] = result[name] / total if total > 0 else 0.0
        result["total_band_power"] = total
        return result

    def compute_dominant_frequency(
        self, frequencies: np.ndarray, psd: np.ndarray,
        low: float = 0.5, high: float = 45.0,
    ) -> float:
        hi = min(high, self.nyquist - 0.5)
        mask = (frequencies >= low) & (frequencies <= hi)
        if not np.any(mask):
            return 0.0
        idx = np.where(mask)[0][int(np.argmax(psd[mask]))]
        return float(frequencies[idx])

    def compute_peak_frequency(
        self, frequencies: np.ndarray, psd: np.ndarray,
        low: float = 0.5, high: float = 45.0,
    ) -> Optional[float]:
        """PSD peak with parabolic interpolation on log power."""
        hi = min(high, self.nyquist - 0.5)
        mask = (frequencies >= low) & (frequencies <= hi)
        if np.count_nonzero(mask) < 3:
            return None
        idxs = np.where(mask)[0]
        local = np.log10(np.maximum(psd[idxs], 1e-12))
        k = int(np.argmax(local))
        idx = idxs[k]
        if idx <= 0 or idx >= len(psd) - 1:
            return float(frequencies[idx])
        y0, y1, y2 = local[k - 1], local[k], local[k + 1]
        denom = y0 - 2 * y1 + y2
        df = frequencies[1] - frequencies[0]
        offset = 0.5 * (y0 - y2) / denom * df if denom < -1e-12 else 0.0
        return float(np.clip(frequencies[idx] + offset, frequencies[idx] - df, frequencies[idx] + df))

    def compute_individual_alpha_peak(
        self, frequencies: np.ndarray, psd: np.ndarray,
        alpha_band: Tuple[float, float] = (8.0, 13.0),
    ) -> Optional[float]:
        """Detect IAP only if a distinct alpha peak exceeds 1.5x the alpha-band median."""
        lo, hi = alpha_band[0], min(alpha_band[1], self.nyquist - 0.5)
        mask = (frequencies >= lo) & (frequencies <= hi)
        if np.count_nonzero(mask) < 3:
            return None
        p = psd[mask]
        max_p = float(np.max(p))
        med_p = float(np.median(p))
        if med_p <= 0 or max_p < 1.5 * med_p:
            return None
        return self.compute_peak_frequency(frequencies, psd, low=lo, high=hi)

    def compute_spectral_centroid(self, frequencies: np.ndarray, psd: np.ndarray) -> Optional[float]:
        hi = min(100.0, self.nyquist - 0.5)
        mask = (frequencies >= 0.5) & (frequencies <= hi)
        total = float(np.sum(psd[mask]))
        return float(np.sum(frequencies[mask] * psd[mask]) / total) if total > 0 else None

    def compute_spectral_bandwidth(
        self, frequencies: np.ndarray, psd: np.ndarray, centroid: Optional[float] = None,
    ) -> Optional[float]:
        if centroid is None:
            centroid = self.compute_spectral_centroid(frequencies, psd)
        hi = min(100.0, self.nyquist - 0.5)
        mask = (frequencies >= 0.5) & (frequencies <= hi)
        total = float(np.sum(psd[mask]))
        if centroid is None or total <= 0:
            return None
        return float(np.sqrt(np.sum(((frequencies[mask] - centroid) ** 2) * psd[mask]) / total))

    def compute_spectral_edge_frequency(
        self, frequencies: np.ndarray, psd: np.ndarray, edge: float = 0.95,
    ) -> Optional[float]:
        hi = min(100.0, self.nyquist - 0.5)
        mask = (frequencies >= 0.5) & (frequencies <= hi)
        p = psd[mask]
        total = float(np.sum(p))
        if total <= 0:
            return None
        cum = np.cumsum(p) / total
        idx = int(np.searchsorted(cum, edge))
        return float(frequencies[mask][min(idx, len(p) - 1)])

    def compute_spectral_entropy(self, frequencies: np.ndarray, psd: np.ndarray) -> Optional[float]:
        hi = min(100.0, self.nyquist - 0.5)
        mask = (frequencies >= 0.5) & (frequencies <= hi)
        p = psd[mask]
        total = float(np.sum(p))
        if total <= 0:
            return None
        prob = p / total
        prob = prob[prob > 0]
        return float(-np.sum(prob * np.log(prob)))  # Shannon entropy in nats

    def compute_spectral_slope(self, frequencies: np.ndarray, psd: np.ndarray,
                               low: float = 1.0, high: float = 40.0) -> Optional[float]:
        """Log-log 1/f exponent with robust iterative rejection of narrowband peaks.

        Aperiodic exponent only; oscillatory peaks are iteratively down-weighted.
        """
        hi = min(high, self.nyquist - 1.0)
        mask = (frequencies >= low) & (frequencies <= hi) & (psd > 0)
        if np.count_nonzero(mask) < 10:
            return None
        x = np.log(frequencies[mask])
        y = np.log(psd[mask])
        keep = np.ones(len(x), dtype=bool)
        for _ in range(3):
            if np.count_nonzero(keep) < 8:
                break
            slope, intercept = np.polyfit(x[keep], y[keep], 1)
            resid = y - (slope * x + intercept)
            mad = max(1.4826 * float(np.median(np.abs(resid[keep]))), 1e-6)
            keep = (resid <= 1.5 * mad) & (resid >= -2.5 * mad)
        return float(slope)

    def channel_psd(self, channel_idx: int, nperseg: Optional[int] = None,
                    max_bins: int = 400) -> Tuple[np.ndarray, np.ndarray]:
        f, psd = self.compute_psd_welch(channel_idx, nperseg)
        hi = min(100.0, self.nyquist - 1e-6)
        mask = f <= hi
        f, psd = f[mask], psd[mask]
        if len(f) > max_bins:
            idx = np.linspace(0, len(f) - 1, max_bins).astype(int)
            f, psd = f[idx], psd[idx]
        return f, psd

    def time_varying_band_power(
        self, bands: Dict[str, Tuple[float, float]],
        window_sec: float = 2.0, overlap: float = 0.5,
        channels: Optional[List[int]] = None,
    ) -> Dict[str, Any]:
        """Sliding-window absolute band power for each channel."""
        channels = channels or list(range(self.n_channels))
        win = max(16, int(round(window_sec * self.sampling_rate)))
        step = max(1, int(round(win * (1.0 - overlap))))
        nperseg = min(win, self.n_samples)
        times = np.arange(0, max(1, (self.n_samples - nperseg) // step + 1)) * step / self.sampling_rate
        out: Dict[str, Dict[str, List[float]]] = {}
        for ch in channels:
            ch_out: Dict[str, List[float]] = {}
            for name, (lo, hi) in bands.items():
                vals = []
                for start in range(0, self.n_samples - nperseg + 1, step):
                    f, psd = self.compute_psd_welch(ch, nperseg=nperseg)
                    vals.append(self.compute_band_power(f, psd, (lo, hi)))
                ch_out[name] = [_safe_list(np.array(vals))][0]
            out[self._ch_name(ch)] = ch_out
        return {
            "times_sec": _safe_list(times),
            "window_sec": window_sec,
            "overlap": overlap,
            "channels": out,
            "units": "µV²",
        }

    def _ch_name(self, idx: int) -> str:
        return f"Channel_{idx+1}"


class TimeFrequencyAnalysis:
    """STFT, Morlet CWT and event-related spectral perturbation."""

    def __init__(self, signal_data: np.ndarray, sampling_rate: float):
        self.signal_data = np.asarray(signal_data, dtype=np.float64)
        self.sampling_rate = float(sampling_rate)
        self.n_channels, self.n_samples = self.signal_data.shape

    def compute_stft(self, channel_idx: int = 0, nperseg: Optional[int] = None,
                     noverlap: Optional[int] = None,
                     f_min: float = 0.5, f_max: float = 100.0
                     ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        x = scipy_signal.detrend(self.signal_data[channel_idx])
        if nperseg is None:
            nperseg = int(min(len(x), max(64, round(self.sampling_rate * 1.0))))
        nperseg = max(16, min(int(nperseg), len(x)))
        noverlap = int(noverlap) if noverlap is not None else nperseg // 2
        noverlap = min(max(0, noverlap), nperseg - 1)
        f, t, Z = scipy_signal.stft(x, fs=self.sampling_rate, window="hann",
                                    nperseg=nperseg, noverlap=noverlap, scaling="density")
        hi = min(f_max, self.sampling_rate / 2 - 0.5)
        mask = (f >= f_min) & (f <= hi)
        return f[mask], t, np.abs(Z[mask]) ** 2

    def compute_cwt(self, channel_idx: int = 0,
                    freqs: Optional[np.ndarray] = None,
                    f_min: float = 1.0, f_max: float = 80.0,
                    n_freqs: int = 48, wavelet: str = "cmor1.5-1.0",
                    max_samples: int = 20000) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Morlet complex wavelet power using PyWavelets' analytic Morlet."""
        x = scipy_signal.detrend(self.signal_data[channel_idx])
        step = max(1, len(x) // max_samples)
        x_ds = x[::step]
        sf_ds = self.sampling_rate / step
        hi = min(f_max, sf_ds / 2 * 0.95)
        if freqs is None:
            freqs = np.geomspace(max(f_min, 0.5), hi, n_freqs)
        else:
            freqs = np.asarray(freqs, dtype=float)
            freqs = freqs[(freqs >= f_min) & (freqs <= hi)]
        central = pywt.central_frequency(wavelet)
        scales = central / freqs
        coef, _ = pywt.cwt(x_ds, scales, wavelet, sampling_period=1.0 / sf_ds)
        power = np.abs(coef) ** 2
        times = np.arange(len(x_ds)) / sf_ds
        return freqs, times, power

    def ersp(self, channel_idx: int, events: List[Any],
             t_pre: float = -0.5, t_post: float = 1.5,
             baseline: Tuple[float, float] = (-0.5, 0.0),
             nperseg: Optional[int] = None) -> Dict[str, Any]:
        """Event-related spectral perturbation (dB relative to baseline power)."""
        if not events:
            return {"available": False, "reason": "Recording has no event markers"}
        t_pre = abs(float(t_pre))
        t_post = float(t_post)
        sf = self.sampling_rate
        win = int(round((t_pre + t_post) * sf))
        if win < 32:
            return {"available": False, "reason": "Requested epoch window is shorter than 32 samples"}
        epochs = []
        for ev in events:
            onset = float(ev.get("onset", ev.get("sample", 0) / sf) if isinstance(ev, dict) else ev.onset)
            center = int(round(onset * sf))
            s0, s1 = center - int(round(t_pre * sf)), center + int(round(t_post * sf))
            if s0 < 0 or s1 > self.n_samples:
                continue
            epochs.append(scipy_signal.detrend(self.signal_data[channel_idx, s0:s1]))
        if not epochs:
            return {"available": False, "reason": "No complete event epochs fit within the recording"}
        nfft = nperseg or max(64, min(win, int(round(sf * 0.5))))
        freqs, t_rel, Z = scipy_signal.stft(np.array(epochs), fs=sf, window="hann",
                                            nperseg=nfft, noverlap=nfft // 2,
                                            axis=-1, scaling="density")
        power = np.mean(np.abs(Z) ** 2, axis=0)  # (freq, time)
        bmask = (t_rel + t_pre >= baseline[0]) & (t_rel + t_pre <= baseline[1])
        if not np.any(bmask):
            return {"available": False, "reason": "Baseline interval falls outside epoch window"}
        base = np.mean(power[:, bmask], axis=1, keepdims=True)
        db = 10 * np.log10(np.maximum(power, 1e-12) / np.maximum(base, 1e-12))
        hi = min(80.0, sf / 2 - 0.5)
        fmask = (freqs >= 0.5) & (freqs <= hi)
        return {
            "available": True, "n_epochs": len(epochs),
            "frequencies": _safe_list(freqs[fmask]),
            "times_sec": _safe_list(t_rel + t_pre),
            "ersp_db": [[finite(v) for v in row] for row in db[fmask]],
            "baseline_sec": list(baseline),
        }


def analyze_frequency(
    data: np.ndarray, sf: float, channel_names: List[str],
    channels: Optional[List[str]] = None,
    bands: Optional[Dict[str, Tuple[float, float]]] = None,
    nperseg: Optional[int] = None,
    time_varying: bool = False,
) -> Dict[str, Any]:
    """Full frequency-domain analysis across selected channels."""
    fa = FrequencyAnalysis(data, sf)
    bands = bands or FREQUENCY_BANDS
    idxs = [channel_names.index(c) for c in channels if c in channel_names] if channels else list(range(len(channel_names)))
    if not idxs:
        raise ValueError("No valid channels selected")

    psd_by_ch: Dict[str, Dict[str, Any]] = {}
    band_power_by_ch: Dict[str, Dict[str, float]] = {}
    spectral_features: Dict[str, Dict[str, Any]] = {}
    supported_bands = [name for name, (lo, hi) in bands.items() if lo < sf / 2 and hi > 0.5]

    for i in idxs:
        name = channel_names[i]
        f, psd = fa.channel_psd(i, nperseg=nperseg)
        psd_by_ch[name] = {"frequencies": _safe_list(f), "psd": _safe_list(psd)}
        bp = fa.compute_all_band_powers(f, psd, bands)
        band_power_by_ch[name] = bp
        centroid = fa.compute_spectral_centroid(f, psd)
        alpha_peak = fa.compute_individual_alpha_peak(f, psd, bands.get("alpha", (8, 13)))
        beta = bp.get("beta", 0.0)
        theta = bp.get("theta", 0.0)
        alpha = bp.get("alpha", 0.0)
        delta = bp.get("delta", 0.0)
        spectral_features[name] = {
            "dominant_frequency_hz": finite(fa.compute_dominant_frequency(f, psd)),
            "peak_frequency_hz": finite(fa.compute_peak_frequency(f, psd)),
            "individual_alpha_peak_hz": finite(alpha_peak),
            "spectral_centroid_hz": finite(centroid),
            "spectral_bandwidth_hz": finite(fa.compute_spectral_bandwidth(f, psd, centroid)),
            "spectral_edge_95_hz": finite(fa.compute_spectral_edge_frequency(f, psd)),
            "spectral_entropy_nats": finite(fa.compute_spectral_entropy(f, psd)),
            "aperiodic_exponent": finite(fa.compute_spectral_slope(f, psd)),
            "band_ratios": {
                "theta_beta": finite(theta / beta if beta > 0 else None),
                "alpha_beta": finite(alpha / beta if beta > 0 else None),
                "delta_theta": finite(delta / theta if theta > 0 else None),
            },
        }

    # Channel-average band power
    mean_bp: Dict[str, float] = {}
    for k in list(band_power_by_ch.values())[0]:
        vals = [v[k] for v in band_power_by_ch.values()]
        mean_bp[k] = float(np.mean(vals)) if vals else 0.0

    out: Dict[str, Any] = {
        "method": "Welch power spectral density (Hann window, 50% overlap, density scaling)",
        "sampling_rate": sf,
        "nyquist_hz": sf / 2,
        "bands_hz": {k: list(v) for k, v in bands.items()},
        "supported_bands": supported_bands,
        "unsupported_bands": [k for k in bands if k not in supported_bands],
        "channels": [channel_names[i] for i in idxs],
        "psd": psd_by_ch,
        "band_power": band_power_by_ch,
        "mean_band_power": mean_bp,
        "spectral_features": spectral_features,
        "units": {"psd": "µV²/Hz", "absolute_band_power": "µV²", "relative_band_power": "fraction"},
        "limitations": [
            "Band power includes any artifact or line noise present in the selected interval.",
            "The aperiodic exponent is a robust log-log slope, not a full periodic/aperiodic model fit.",
        ],
    }
    if time_varying:
        out["time_varying_band_power"] = fa.time_varying_band_power(bands, channels=idxs)
    return out
