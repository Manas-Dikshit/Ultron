"""Numerical equivalence between the compiled C++ kernels and independent references."""

from __future__ import annotations

import math

import numpy as np
import pytest

from backend.app.core import native
from backend.app.core.native import (
    band_power_trapezoid,
    column_means,
    correlation_matrix,
    permutation_entropy,
    rolling_rms,
    sample_entropy,
)


def _ref_rolling_rms(x: np.ndarray, window: int) -> np.ndarray:
    return np.array([np.sqrt(np.mean(x[i:i + window] ** 2)) for i in range(len(x) - window + 1)])


def _ref_sample_entropy(x: np.ndarray, m: int, r: float) -> float:
    """Direct Richman & Moorman (2000) SampEn = -ln(A/B), independent of backend code."""
    n = len(x)
    def matches(w: int) -> int:
        total = 0
        for i in range(n - w + 1):
            for j in range(n - w + 1):
                if i != j and np.max(np.abs(x[i:i + w] - x[j:j + w])) <= r:
                    total += 1
        return total
    b = matches(m)
    a = matches(m + 1)
    n_m, n_m1 = n - m, n - m - 1
    if b == 0 or a == 0 or n_m1 <= 1:
        return -1.0
    B = b / (n_m * (n_m - 1.0))
    A = a / (n_m1 * (n_m1 - 1.0))
    return float(-np.log(A / B))


def _ref_permutation_entropy(x: np.ndarray, order: int) -> float:
    """Direct normalized Bandt-Pompe permutation entropy, independent of backend code."""
    from collections import Counter
    patterns = Counter()
    for i in range(len(x) - order + 1):
        w = x[i:i + order]
        patterns[tuple(np.argsort(w, kind="stable"))] += 1
    counts = np.array(list(patterns.values()), dtype=float)
    p = counts / counts.sum()
    return float(-np.sum(p * np.log(p)) / np.log(math.factorial(order)))


def test_native_info_contract():
    info = native.native_info()
    assert set(info["functions"]) == {
        "rolling_rms", "column_means", "band_power_trapezoid",
        "correlation_matrix", "sample_entropy", "permutation_entropy",
    }
    assert info["backend"] in ("cpp-pybind11", "python-numpy")
    assert info["available"] == (info["backend"] == "cpp-pybind11")


@pytest.mark.skipif(not native.NATIVE_AVAILABLE, reason="Native C++ extension is not built")
def test_kernels_match_independent_references():
    rng = np.random.default_rng(1234)
    x = rng.normal(0.0, 25.0, size=256)

    np.testing.assert_allclose(rolling_rms(x, 32), _ref_rolling_rms(x, 32), rtol=1e-12, atol=1e-10)

    m = rng.normal(0.0, 1.0, size=(4, 500))
    np.testing.assert_allclose(column_means(m), m.mean(axis=0), rtol=1e-12, atol=1e-12)

    f = np.linspace(0.0, 50.0, 501)
    psd = 1.0 / (1.0 + f) + 0.05 * np.sin(f)
    mask = (f >= 8.0) & (f <= 13.0)
    assert band_power_trapezoid(f, psd, 8.0, 13.0) == pytest.approx(
        float(np.trapezoid(psd[mask], f[mask])), rel=1e-12, abs=1e-12
    )

    rows = rng.normal(size=(5, 300))
    rows[1] = rows[0] * 2.0 + 1.0
    rows[2] = -rows[0]
    expected_corr = np.corrcoef(rows)
    np.testing.assert_allclose(correlation_matrix(rows), expected_corr, rtol=1e-12, atol=1e-12)

    r = 0.2 * np.std(x)
    assert sample_entropy(x, m=2, r=r) == pytest.approx(
        _ref_sample_entropy(x, 2, r), rel=1e-9, abs=1e-9
    )
    assert permutation_entropy(x, order=3) == pytest.approx(
        _ref_permutation_entropy(x, 3), rel=1e-12, abs=1e-12
    )


@pytest.mark.skipif(not native.NATIVE_AVAILABLE, reason="Native C++ extension is not built")
def test_entropy_distinguishes_regular_from_random():
    t = np.arange(512)
    regular = np.sin(2 * np.pi * t / 32.0)
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 1, size=512)
    assert sample_entropy(regular) < sample_entropy(noise)
