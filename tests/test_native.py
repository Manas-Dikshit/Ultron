"""Numerical equivalence between the compiled C++ kernels and Python/NumPy references."""

from __future__ import annotations

import numpy as np
import pytest

from backend.app.core import native
from backend.app.core.native import (
    _py_band_power,
    _py_column_means,
    _py_corr_matrix,
    _py_permutation_entropy,
    _py_rolling_rms,
    _py_sample_entropy,
    band_power_trapezoid,
    column_means,
    correlation_matrix,
    permutation_entropy,
    rolling_rms,
    sample_entropy,
)


def test_native_info_contract():
    info = native.native_info()
    assert set(info["functions"]) == {
        "rolling_rms", "column_means", "band_power_trapezoid",
        "correlation_matrix", "sample_entropy", "permutation_entropy",
    }
    assert info["backend"] in ("cpp-pybind11", "python-numpy")
    assert info["available"] == (info["backend"] == "cpp-pybind11")


@pytest.mark.skipif(not native.NATIVE_AVAILABLE, reason="Native C++ extension is not built")
def test_kernels_match_python_references():
    rng = np.random.default_rng(1234)
    x = rng.normal(0.0, 25.0, size=1024)

    np.testing.assert_allclose(rolling_rms(x, 64), _py_rolling_rms(x, 64), rtol=1e-12, atol=1e-10)

    m = rng.normal(0.0, 1.0, size=(4, 500))
    np.testing.assert_allclose(column_means(m), _py_column_means(m), rtol=1e-12, atol=1e-12)

    f = np.linspace(0.0, 50.0, 501)
    psd = 1.0 / (1.0 + f) + 0.05 * np.sin(f)
    assert band_power_trapezoid(f, psd, 8.0, 13.0) == pytest.approx(
        _py_band_power(f, psd, 8.0, 13.0), rel=1e-12, abs=1e-12
    )

    rows = rng.normal(size=(5, 300))
    rows[1] = rows[0] * 2.0 + 1.0  # perfect positive correlation
    rows[2] = -rows[0]             # perfect negative correlation
    np.testing.assert_allclose(correlation_matrix(rows), _py_corr_matrix(rows), rtol=1e-12, atol=1e-12)
    assert correlation_matrix(rows)[0, 1] == pytest.approx(1.0, abs=1e-12)
    assert correlation_matrix(rows)[0, 2] == pytest.approx(-1.0, abs=1e-12)

    assert sample_entropy(x, m=2) == pytest.approx(_py_sample_entropy(x, m=2), rel=1e-9, abs=1e-9)
    assert permutation_entropy(x, order=3) == pytest.approx(
        _py_permutation_entropy(x, order=3), rel=1e-12, abs=1e-12
    )


@pytest.mark.skipif(not native.NATIVE_AVAILABLE, reason="Native C++ extension is not built")
def test_entropy_distinguishes_regular_from_random():
    t = np.arange(2048)
    regular = np.sin(2 * np.pi * t / 32.0)
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 1, size=2048)
    assert sample_entropy(regular) < sample_entropy(noise)
