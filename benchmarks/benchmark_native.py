"""Numerical equivalence and timing benchmark for native C++ vs NumPy kernels.

Usage (from repository root):
    python benchmarks/benchmark_native.py
    python benchmarks/benchmark_native.py --json results.json

The benchmark runs the same inputs through the pybind11 extension and the
independent Python fallback in backend/app/core/native.py, verifies numerical
agreement, and reports median wall-clock timings with speedup ratios.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.native import (  # noqa: E402
    NATIVE_AVAILABLE,
    NATIVE_BACKEND,
    _py_band_power,
    _py_column_means,
    _py_corr_matrix,
    _py_permutation_entropy,
    _py_rolling_rms,
    _py_sample_entropy,
    band_power_trapezoid,
    correlation_matrix,
    permutation_entropy,
    rolling_rms,
    sample_entropy,
)

try:
    import ultron_native as ext  # type: ignore
except Exception:
    sys.path.insert(0, str(ROOT / "native"))
    try:
        import ultron_native as ext  # type: ignore
    except Exception:
        ext = None


def _timed(fn: Callable[[], Any], repeats: int) -> float:
    fn()  # warm-up
    best: List[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        best.append(time.perf_counter() - t0)
    return float(np.median(best))


def build_cases() -> List[Dict[str, Any]]:
    rng = np.random.default_rng(20261227)
    sf = 256.0
    t = np.arange(0, 8, 1 / sf)
    signal = (
        10.0 * np.sin(2 * np.pi * 10 * t)
        + 3.0 * np.sin(2 * np.pi * 2 * t)
        + rng.normal(0, 1.0, size=t.size)
    )
    rows = np.array([signal + 0.3 * rng.normal(size=t.size) for _ in range(8)])
    f = np.linspace(0.0, 100.0, 1001)
    psd = 1.0 / (1.0 + f) + 0.05 * np.sin(f)
    r = 0.2 * float(np.std(signal))

    return [
        {
            "name": "rolling_rms",
            "args": (signal, 256),
            "native": lambda a, w: ext.rolling_rms(a, w),
            "python": lambda a, w: _py_rolling_rms(a, w),
            "tolerance": (1e-9, 1e-9),
        },
        {
            "name": "column_means",
            "args": (rows,),
            "native": lambda a: ext.column_means(a),
            "python": lambda a: _py_column_means(a),
            "tolerance": (1e-9, 1e-9),
        },
        {
            "name": "band_power_trapezoid",
            "args": (f, psd, 8.0, 13.0),
            "native": lambda a, b, lo, hi: ext.band_power_trapezoid(a, b, lo, hi),
            "python": lambda a, b, lo, hi: _py_band_power(a, b, lo, hi),
            "tolerance": (1e-9, 1e-9),
        },
        {
            "name": "correlation_matrix",
            "args": (rows,),
            "native": lambda a: ext.correlation_matrix(a),
            "python": lambda a: _py_corr_matrix(a),
            "tolerance": (1e-9, 1e-9),
        },
        # 5 channels x 800 samples: large enough for meaningful O(n^2) template matching.
        {
            "name": "sample_entropy",
            "args": (signal[:800], 2, r),
            "native": lambda a, m, rr: ext.sample_entropy(a, m, rr),
            "python": lambda a, m, rr: _py_sample_entropy(a, m, rr),
            "tolerance": (1e-9, 1e-9),
        },
        {
            "name": "permutation_entropy",
            "args": (signal, 3),
            "native": lambda a, o: ext.permutation_entropy(a, o),
            "python": lambda a, o: _py_permutation_entropy(a, o),
            "tolerance": (1e-9, 1e-9),
        },
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--json", type=Path, default=None, help="Optional JSON output path")
    args = ap.parse_args()

    print(f"Native backend: {NATIVE_BACKEND} (available={NATIVE_AVAILABLE})")
    if ext is None or not NATIVE_AVAILABLE:
        print("Native extension is not importable; build with: python native/build_native.py")
        return 2

    results = []
    for case in build_cases():
        native_val = case["native"](*case["args"])
        python_val = case["python"](*case["args"])
        a, b = np.asarray(native_val, dtype=float), np.asarray(python_val, dtype=float)
        rtol, atol = case["tolerance"]
        if a.shape != b.shape:
            raise AssertionError(f"{case['name']}: shape mismatch {a.shape} vs {b.shape}")
        max_diff = float(np.max(np.abs(a - b))) if a.size else 0.0
        np.testing.assert_allclose(a, b, rtol=rtol, atol=atol, err_msg=case["name"])
        t_native = _timed(lambda: case["native"](*case["args"]), args.repeats)
        t_python = _timed(lambda: case["python"](*case["args"]), args.repeats)
        row = {
            "kernel": case["name"],
            "max_abs_diff": max_diff,
            "native_ms": round(1000 * t_native, 4),
            "python_ms": round(1000 * t_python, 4),
            "speedup": round(t_python / max(t_native, 1e-12), 2),
        }
        results.append(row)
        print(f"{row['kernel']:24s} diff={max_diff:.3e}  "
              f"native={row['native_ms']:9.4f} ms  python={row['python_ms']:9.4f} ms  "
              f"speedup={row['speedup']:7.2f}x")

    if args.json:
        args.json.write_text(json.dumps({"backend": NATIVE_BACKEND, "results": results}, indent=2),
                             encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
