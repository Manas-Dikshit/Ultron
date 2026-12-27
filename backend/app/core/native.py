"""Python bindings to the native C++ computational kernel with verified fallback.

The native extension is built via pybind11/CMake (see native/). Every function
exposes the same contract in Python and C++, and numerical equivalence is
checked in tests within documented tolerances.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

_native = None
NATIVE_AVAILABLE = False
NATIVE_BACKEND = "python-numpy"


def _load_native():
    global _native, NATIVE_AVAILABLE, NATIVE_BACKEND
    try:
        import ultron_native as mod  # type: ignore
        _native = mod
        NATIVE_AVAILABLE = True
        NATIVE_BACKEND = "cpp-pybind11"
        return
    except Exception:
        pass
    # Development fallback: load from repo-root/native without requiring installation.
    try:
        import sys
        from pathlib import Path

        native_dir = Path(__file__).resolve().parents[3] / "native"
        if native_dir.exists():
            p = str(native_dir)
            if p not in sys.path:
                sys.path.insert(0, p)
            import ultron_native as mod  # type: ignore

            _native = mod
            NATIVE_AVAILABLE = True
            NATIVE_BACKEND = "cpp-pybind11"
            return
    except Exception:
        _native = None
        NATIVE_AVAILABLE = False
        NATIVE_BACKEND = "python-numpy"


_load_native()


def native_info() -> Dict[str, Any]:
    return {
        "available": NATIVE_AVAILABLE,
        "backend": NATIVE_BACKEND,
        "functions": ["rolling_rms", "column_means", "band_power_trapezoid",
                      "correlation_matrix", "sample_entropy", "permutation_entropy"],
    }


def _py_rolling_rms(x: np.ndarray, window: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    if window <= 0 or window > len(x):
        raise ValueError("Invalid rolling window")
    sq = np.concatenate([[0.0], np.cumsum(x * x)])
    return np.sqrt(np.maximum((sq[window:] - sq[:-window]) / window, 0.0))


def _py_column_means(x: np.ndarray) -> np.ndarray:
    return np.asarray(x, dtype=np.float64).mean(axis=0)


def _py_band_power(f: np.ndarray, psd: np.ndarray, lo: float, hi: float) -> float:
    mask = (f >= lo) & (f <= hi)
    if np.count_nonzero(mask) < 2:
        return 0.0
    return float(np.trapezoid(psd[mask], f[mask]))


def _py_corr_matrix(x: np.ndarray) -> np.ndarray:
    """ correlations for (samples, channels) or (channels, samples) rows-as-variables."""
    x = np.asarray(x, dtype=np.float64)
    z = x - x.mean(axis=1, keepdims=True)
    norm = np.linalg.norm(z, axis=1, keepdims=True)
    z = z / np.where(norm > 0, norm, 1.0)
    return np.clip(z @ z.T, -1.0, 1.0)


def _py_sample_entropy(x: np.ndarray, m: int, r: float) -> float:
    from ..analysis.statistics import StatisticalFeatures
    v = StatisticalFeatures.compute_sample_entropy(np.asarray(x, dtype=np.float64), m=m, r=r)
    return float(v) if v is not None and np.isfinite(v) else -1.0


def _py_permutation_entropy(x: np.ndarray, order: int) -> float:
    from ..analysis.statistics import StatisticalFeatures
    v = StatisticalFeatures.compute_permutation_entropy(np.asarray(x, dtype=np.float64), order=order)
    return float(v) if v is not None else -1.0


def rolling_rms(x: np.ndarray, window: int) -> np.ndarray:
    x = np.ascontiguousarray(x, dtype=np.float64)
    if _native is not None:
        return np.asarray(_native.rolling_rms(x, int(window)), dtype=np.float64)
    return _py_rolling_rms(x, int(window))


def column_means(x: np.ndarray) -> np.ndarray:
    x = np.ascontiguousarray(x, dtype=np.float64)
    if _native is not None:
        return np.asarray(_native.column_means(x), dtype=np.float64)
    return _py_column_means(x)


def band_power_trapezoid(f: np.ndarray, psd: np.ndarray, lo: float, hi: float) -> float:
    f = np.ascontiguousarray(f, dtype=np.float64)
    psd = np.ascontiguousarray(psd, dtype=np.float64)
    if _native is not None:
        return float(_native.band_power_trapezoid(f, psd, float(lo), float(hi)))
    return _py_band_power(f, psd, float(lo), float(hi))


def correlation_matrix(x: np.ndarray) -> np.ndarray:
    x = np.ascontiguousarray(x, dtype=np.float64)
    if _native is not None:
        return np.asarray(_native.correlation_matrix(x), dtype=np.float64)
    return _py_corr_matrix(x)


def sample_entropy(x: np.ndarray, m: int = 2, r: Optional[float] = None) -> float:
    x = np.ascontiguousarray(x, dtype=np.float64)
    r = float(r if r is not None else 0.2 * np.std(x))
    if _native is not None:
        return float(_native.sample_entropy(x, int(m), r))
    return _py_sample_entropy(x, int(m), r)


def permutation_entropy(x: np.ndarray, order: int = 3) -> float:
    x = np.ascontiguousarray(x, dtype=np.float64)
    if _native is not None:
        return float(_native.permutation_entropy(x, int(order)))
    return _py_permutation_entropy(x, int(order))
