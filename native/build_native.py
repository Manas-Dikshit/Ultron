"""Build the optional C++ pybind11 extension `ultron_native` with local compilers.

Usage:
    python native/build_native.py

The compiled module is placed in `native/` and loaded by backend/app/core/native.py.
Works with MSVC (cl.exe), MinGW/GCC (g++), or clang++ without requiring CMake.
A CMakeLists.txt is also provided for toolchains that prefer CMake.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_NAME = "ultron_native" + sysconfig.get_config_var("EXT_SUFFIX")
OUT = ROOT / OUT_NAME


def includes() -> list[str]:
    import pybind11

    return [
        sysconfig.get_paths()["include"],
        pybind11.get_include(),
    ]


def try_compile(cmd: list[str], label: str) -> bool:
    print(f"Trying {label}: {' '.join(cmd)}")
    try:
        res = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as exc:
        print(f"  unavailable: {exc}")
        return False
    if res.returncode == 0:
        print(f"  success -> {OUT}")
        return True
    print(f"  failed (exit {res.returncode}):\n{(res.stderr or res.stdout)[-2000:]}")
    return False


def main() -> int:
    inc = [f"-I{p}" for p in includes()]
    src = str(ROOT / "kernels.cpp")
    candidates: list[tuple[list[str], str]] = []

    # MSVC via setuptools/distutils environment if cl.exe is on PATH
    if shutil.which("cl"):
        candidates.append((
            ["cl", "/nologo", "/std:c++14", "/O2", "/LD", "/EHsc", *[f"/I{p}" for p in includes()],
             src, f"/Fe:{OUT}"],
            "MSVC cl",
        ))

    for cxx in ("g++", "clang++", "x86_64-w64-mingw32-g++"):
        if shutil.which(cxx):
            candidates.append((
                [cxx, "-O3", "-std=c++14", "-shared", "-fPIC", *inc, src,
                 "-o", str(OUT)],
                cxx,
            ))
            # MinGW on Windows also needs -static-libgcc/-static-libstdc++ to be portable
            if sys.platform == "win32" and "g++" in cxx:
                candidates.append((
                    [cxx, "-O3", "-std=c++14", "-shared", "-static-libgcc", "-static-libstdc++",
                     *inc, src, "-o", str(OUT)],
                    f"{cxx} (static runtime)",
                ))

    if not candidates:
        print("No C++ compiler found; Python/NumPy fallback remains active.")
        return 1

    for cmd, label in candidates:
        if try_compile(cmd, label):
            try:
                sys.path.insert(0, str(ROOT))
                import ultron_native  # noqa: F401

                print("Import verification: OK")
                return 0
            except Exception as exc:
                print(f"Import verification failed: {exc}")
                if OUT.exists():
                    OUT.unlink()
    print("Native build unsuccessful; Python/NumPy fallback remains active.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
