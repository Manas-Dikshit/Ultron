"""Statistical, complexity and comparison analysis for EEG time series."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy import stats as scipy_stats

from .spectral import finite


class StatisticalFeatures:
    """Per-channel descriptive statistics, Hjorth parameters and complexity metrics."""

    @staticmethod
    def compute_mean(x: np.ndarray) -> float:
        return float(np.mean(x))

    @staticmethod
    def compute_median(x: np.ndarray) -> float:
        return float(np.median(x))

    @staticmethod
    def compute_variance(x: np.ndarray) -> float:
        return float(np.var(x, ddof=1)) if len(x) > 1 else 0.0

    @staticmethod
    def compute_std(x: np.ndarray) -> float:
        return float(np.std(x, ddof=1)) if len(x) > 1 else 0.0

    @staticmethod
    def compute_rms(x: np.ndarray) -> float:
        return float(np.sqrt(np.mean(np.square(x))))

    @staticmethod
    def compute_peak_to_peak(x: np.ndarray) -> float:
        return float(np.ptp(x))

    @staticmethod
    def compute_skewness(x: np.ndarray) -> float:
        return float(scipy_stats.skew(x, bias=False)) if len(x) > 2 else 0.0

    @staticmethod
    def compute_kurtosis(x: np.ndarray) -> float:
        return float(scipy_stats.kurtosis(x, bias=False)) if len(x) > 3 else 0.0

    @staticmethod
    def compute_quantiles(x: np.ndarray, qs: Optional[List[float]] = None) -> Dict[str, float]:
        qs = qs or [0.05, 0.25, 0.5, 0.75, 0.95]
        vals = np.quantile(x, qs)
        return {f"q{int(q * 100)}": finite(v) for q, v in zip(qs, vals)}

    @staticmethod
    def compute_zero_crossing_rate(x: np.ndarray) -> float:
        centered = x - np.mean(x)
        return float(np.mean(np.diff(np.signbit(centered)) != 0)) if len(x) > 1 else 0.0

    @staticmethod
    def compute_autocorrelation(x: np.ndarray, max_lag: int = 50) -> List[float]:
        x = x - np.mean(x)
        var = float(np.dot(x, x))
        if var <= 0:
            return [0.0] * min(max_lag, len(x))
        n_fft = 1 << (2 * len(x) - 1).bit_length()
        ac = np.fft.irfft(np.abs(np.fft.rfft(x, n_fft)) ** 2, n_fft)[:len(x)] / var
        return [_safe_float(ac[k]) for k in range(min(max_lag + 1, len(x)))]

    @staticmethod
    def compute_hjorth_parameters(x: np.ndarray) -> Dict[str, float]:
        activity = float(np.var(x))
        d1 = np.diff(x)
        d2 = np.diff(d1)
        var1 = float(np.var(d1)) if len(d1) > 1 else 0.0
        var2 = float(np.var(d2)) if len(d2) > 1 else 0.0
        mobility = float(np.sqrt(var1 / activity)) if activity > 0 else 0.0
        complexity = float(np.sqrt(var2 / var1) / mobility) if var1 > 0 and mobility > 0 else 0.0
        return {"activity": activity, "mobility": mobility, "complexity": complexity}

    @staticmethod
    def compute_sample_entropy(x: np.ndarray, m: int = 2, r: Optional[float] = None,
                               max_len: int = 5000) -> Optional[float]:
        """Sample entropy using Chebyshev template matching (Richman & Moorman 2000).

        Uses the standard definition: SampEn(m,r,N) = -ln(A/B), where
        B = sum_i B_i/(N-m-1) over N-m templates and A analogously for m+1.
        """
        x = np.asarray(x, dtype=np.float64)[:max_len]
        n = len(x)
        r = float(r if r is not None else 0.2 * np.std(x))
        if r <= 0 or n < m + 2 or m < 1:
            return None
        # Prefer the verified native kernel for this O(n^2) hot path.
        try:
            from ..core.native import sample_entropy as _native_sampen, NATIVE_AVAILABLE
            if NATIVE_AVAILABLE:
                v = _native_sampen(x, int(m), float(r))
                if np.isfinite(v) and v >= 0:
                    return float(v)
                return None
        except Exception:
            pass

        def _matches(w: int) -> Tuple[int, int]:
            n_v = n - w + 1
            if n_v <= 1:
                return 0, 0
            strides = (x.strides[0],) + x.strides
            mat = np.lib.stride_tricks.as_strided(x, shape=(n_v, w), strides=strides)
            total = 0
            block = 128
            for i in range(0, n_v, block):
                a = mat[i:i + block]
                d = np.max(np.abs(a[:, None, :] - mat[None, :, :]), axis=2)
                rows = np.arange(i, min(i + block, n_v))
                d[np.arange(len(rows)), rows] = np.inf
                total += int(np.count_nonzero(d <= r))
            return total, n_v

        b, n_m = _matches(m)
        a, n_m1 = _matches(m + 1)
        if b == 0 or a == 0:
            return None
        # Standard Richman & Moorman normalization
        B = b / (n_m * (n_m - 1))
        A = a / (n_m1 * (n_m1 - 1))
        return float(-np.log(A / B))

    @staticmethod
    def compute_approximate_entropy(x: np.ndarray, m: int = 2, r: Optional[float] = None,
                                    max_len: int = 2000) -> Optional[float]:
        x = np.asarray(x, dtype=np.float64)[:max_len]
        n = len(x)
        r = float(r if r is not None else 0.2 * np.std(x))
        if r <= 0 or n < m + 3:
            return None

        def _phi(w: int) -> float:
            n_v = n - w + 1
            strides = (x.strides[0],) + x.strides
            mat = np.lib.stride_tricks.as_strided(x, shape=(n_v, w), strides=strides)
            counts = np.zeros(n_v)
            for i in range(0, n_v, 128):
                d = np.max(np.abs(mat[i:i + 128, None, :] - mat[None, :, :]), axis=2)
                counts[i:i + 128] = np.count_nonzero(d <= r, axis=1) / n_v
            return float(np.mean(np.log(np.maximum(counts, 1e-12))))

        return float(_phi(m) - _phi(m + 1))

    @staticmethod
    def compute_permutation_entropy(x: np.ndarray, order: int = 3, delay: int = 1,
                                    max_len: int = 10000) -> Optional[float]:
        """Bandt-Pompe permutation entropy normalized to [0, 1]."""
        x = np.asarray(x, dtype=np.float64)[:max_len]
        n = len(x)
        if order < 2 or order > 7 or n < order * delay + 2:
            return None
        idx = np.arange(n - (order - 1) * delay)
        patterns = np.column_stack([x[idx + k * delay] for k in range(order)])
        # Rank-based pattern encoding (stable for ties)
        orders = np.argsort(patterns, axis=1, kind="stable")
        codes = np.zeros(len(orders), dtype=np.int64)
        for k in range(order):
            codes = codes * order + orders[:, k]
        _, counts = np.unique(codes, return_counts=True)
        p = counts / counts.sum()
        import math
        n_perm = math.factorial(order)
        h = -float(np.sum(p * np.log(p))) / math.log(n_perm)
        return float(np.clip(h, 0.0, 1.0))

    @staticmethod
    def compute_higuchi_fractal_dimension(x: np.ndarray, k_max: int = 10,
                                          max_len: int = 4000) -> Optional[float]:
        """Higuchi fractal dimension from log(length) vs log(1/k)."""
        x = np.asarray(x, dtype=np.float64)[:max_len]
        n = len(x)
        if n < 64:
            return None
        ks = np.arange(1, min(k_max, n // 8) + 1)
        lengths = []
        for k in ks:
            total = 0.0
            for m in range(k):
                idx = np.arange(m, n, k)
                if len(idx) < 2:
                    continue
                seg = x[idx]
                L = float(np.sum(np.abs(np.diff(seg)))) * (n - 1) / (k * (len(seg) - 1))
                total += L
            lengths.append(total / k)
        slope, _ = np.polyfit(np.log(1.0 / ks), np.log(np.maximum(lengths, 1e-12)), 1)
        return float(slope)

    @staticmethod
    def compute_hurst_exponent(x: np.ndarray, max_lag: int = 64,
                               max_len: int = 8000) -> Optional[float]:
        """Hurst exponent via rescaled range (R/S) analysis."""
        x = np.asarray(x, dtype=np.float64)[:max_len]
        n = len(x)
        if n < 128:
            return None
        lags = np.unique(np.logspace(1, np.log10(min(max_lag, n // 4)), 12).astype(int))
        rs = []
        for lag in lags:
            chunks = x[: (n // lag) * lag].reshape(-1, lag)
            means = chunks.mean(axis=1, keepdims=True)
            cumdev = np.cumsum(chunks - means, axis=1)
            R = np.ptp(cumdev, axis=1)
            S = chunks.std(axis=1)
            valid = (R > 0) & (S > 0)
            if np.any(valid):
                rs.append(float(np.mean(R[valid] / S[valid])))
        if len(rs) < 3:
            return None
        slope, _ = np.polyfit(np.log(lags[:len(rs)]), np.log(rs), 1)
        return float(slope)

    @staticmethod
    def compute_dfa(x: np.ndarray, scales: Optional[List[int]] = None,
                    max_len: int = 10000) -> Optional[float]:
        """Detrended fluctuation analysis scaling exponent alpha."""
        x = np.asarray(x, dtype=np.float64)[:max_len]
        n = len(x)
        if n < 128:
            return None
        profile = np.cumsum(x - np.mean(x))
        if scales is None:
            scales = np.unique(np.logspace(np.log10(8), np.log10(min(n // 4, 512)), 12).astype(int))
        fluctuations = []
        for s in scales:
            n_win = n // s
            if n_win < 2:
                continue
            seg = profile[:n_win * s].reshape(n_win, s)
            t = np.arange(s)
            # Linear detrend per segment
            slope = np.polyfit(t, seg.T, 1)[0]  # (n_win,)
            intercept = np.mean(seg, axis=1) - slope * np.mean(t)
            trend = slope[:, None] * t[None, :] + intercept[:, None]
            fluctuations.append(float(np.sqrt(np.mean((seg - trend) ** 2))))
        if len(fluctuations) < 3:
            return None
        slope, _ = np.polyfit(np.log(scales[:len(fluctuations)]), np.log(np.maximum(fluctuations, 1e-12)), 1)
        return float(slope)

    @classmethod
    def extract(cls, x: np.ndarray, complexity: bool = True) -> Dict[str, Any]:
        x = np.asarray(x, dtype=np.float64)
        out: Dict[str, Any] = {
            "mean": cls.compute_mean(x),
            "median": cls.compute_median(x),
            "variance": cls.compute_variance(x),
            "std": cls.compute_std(x),
            "rms": cls.compute_rms(x),
            "peak_to_peak": cls.compute_peak_to_peak(x),
            "skewness": cls.compute_skewness(x),
            "kurtosis": cls.compute_kurtosis(x),
            "quantiles": cls.compute_quantiles(x),
            "zero_crossing_rate": cls.compute_zero_crossing_rate(x),
            "autocorrelation": cls.compute_autocorrelation(x),
            "hjorth": cls.compute_hjorth_parameters(x),
        }
        if complexity:
            out["sample_entropy"] = cls.compute_sample_entropy(x)
            out["approximate_entropy"] = cls.compute_approximate_entropy(x)
            out["permutation_entropy"] = cls.compute_permutation_entropy(x)
            out["higuchi_fractal_dimension"] = cls.compute_higuchi_fractal_dimension(x)
            out["hurst_exponent"] = cls.compute_hurst_exponent(x)
            out["dfa_alpha"] = cls.compute_dfa(x)
        return out


def _safe_float(v: float) -> float:
    return finite(v) if np.isfinite(v) else 0.0


def compare_features(
    a: Dict[str, List[float]], b: Dict[str, List[float]],
    alpha: float = 0.05, n_permutations: int = 2000, seed: int = 42,
) -> Dict[str, Any]:
    """Compare two sets of window-level features with Welch t-test + permutation test.

    Inputs must be independent window-level summary features (not raw autocorrelated
    EEG samples). Uses Holm correction across features.
    """
    rng = np.random.default_rng(seed)
    results = []
    for key in sorted(set(a) & set(b)):
        x = np.asarray(a[key], dtype=float)
        y = np.asarray(b[key], dtype=float)
        x, y = x[np.isfinite(x)], y[np.isfinite(y)]
        if len(x) < 3 or len(y) < 3:
            results.append({"feature": key, "available": False,
                            "reason": "Fewer than 3 non-empty windows in one or both intervals"})
            continue
        diff = float(np.mean(x) - np.mean(y))
        pooled = np.sqrt(((len(x) - 1) * np.var(x, ddof=1) + (len(y) - 1) * np.var(y, ddof=1))
                         / (len(x) + len(y) - 2))
        cohens_d = diff / pooled if pooled > 0 else 0.0
        t, p_t = scipy_stats.ttest_ind(x, y, equal_var=False)
        # Block-independent permutation test on window summaries
        combined = np.concatenate([x, y])
        n_x = len(x)
        null = np.empty(n_permutations)
        for i in range(n_permutations):
            perm = rng.permutation(combined)
            null[i] = np.mean(perm[:n_x]) - np.mean(perm[n_x:])
        p_perm = float((1 + np.count_nonzero(np.abs(null) >= abs(diff))) / (n_permutations + 1))
        # Bootstrap 95% CI for difference of means
        boot = np.empty(1000)
        for i in range(1000):
            boot[i] = (np.mean(rng.choice(x, len(x), replace=True))
                       - np.mean(rng.choice(y, len(y), replace=True)))
        ci = [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))]
        results.append({
            "feature": key, "available": True,
            "mean_a": float(np.mean(x)), "mean_b": float(np.mean(y)),
            "difference": diff, "ci_95": ci,
            "cohens_d": float(cohens_d),
            "welch_t": float(t), "welch_p": float(p_t),
            "permutation_p": p_perm,
            "n_windows_a": len(x), "n_windows_b": len(y),
        })
    # Holm-Bonferroni correction on permutation p-values
    valid = [r for r in results if r.get("available")]
    order = sorted(range(len(valid)), key=lambda i: valid[i]["permutation_p"])
    m = len(valid)
    for rank, idx in enumerate(order):
        valid[idx]["holm_adjusted_p"] = min(1.0, valid[idx]["permutation_p"] * (m - rank))
        valid[idx]["significant_after_correction"] = valid[idx]["holm_adjusted_p"] < alpha
    return {
        "method": "Welch t-test, two-sided permutation test on non-overlapping window features, "
                  "bootstrap 95% CI, Holm-Bonferroni correction",
        "alpha": alpha, "n_permutations": n_permutations,
        "note": "Raw EEG samples are autocorrelated; comparisons use window-level features as "
                "observations rather than individual samples.",
        "results": results,
    }
