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


def try_compile(cmd: list[str] | str, label: str, shell: bool = False) -> bool:
    shown = cmd if isinstance(cmd, str) else " ".join(cmd)
    print(f"Trying {label}: {shown}")
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, shell=shell)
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
    candidates: list[tuple[list[str] | str, str, bool]] = []  # (cmd, label, shell)

    # Prefer MSVC when Visual Studio Build Tools are installed (full C++11/14 runtime).
    vcvars = None
    for root in (os.environ.get("VSINSTALLDIR"),
                 r"C:\Program Files\Microsoft Visual Studio\2022\BuildTools",
                 r"C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools",
                 r"C:\Program Files\Microsoft Visual Studio\2022\Community"):
        if not root:
            continue
        for candidate in ("VC/Auxiliary/Build/vcvars64.bat", "VC/Auxiliary/Build/vcvarsall.bat"):
            p = Path(root) / candidate
            if p.exists():
                vcvars = p
                break
        if vcvars:
            break
    libdir = sysconfig.get_config_var("LIBDIR") or str(Path(sys.base_prefix) / "libs")
    pyver = f"python{sys.version_info.major}{sys.version_info.minor}"
    if vcvars or shutil.which("cl"):
        cl_line = (
            f'cl /nologo /std:c++14 /O2 /LD /EHsc /MD '
            f'/I"{includes()[0]}" /I"{includes()[1]}" '
            f'"{src}" /Fe:"{OUT}" /link /LIBPATH:"{libdir}" {pyver}.lib'
        )
        if vcvars:
            bat = ROOT / "_build_native_tmp.bat"
            bat.write_text(
                f'@echo off\r\ncall "{vcvars}" >nul\r\n{cl_line}\r\n',
                encoding="utf-8",
            )
            candidates.append((str(bat), "MSVC cl (vcvars)", True))
        else:
            candidates.append((cl_line, "MSVC cl", True))

    for cxx in ("g++", "clang++", "x86_64-w64-mingw32-g++"):
        if shutil.which(cxx):
            candidates.append((
                [cxx, "-O3", "-std=c++14", "-shared", "-fPIC", *inc, src,
                 "-o", str(OUT)],
                cxx, False,
            ))

    if not candidates:
        print("No C++ compiler found; Python/NumPy fallback remains active.")
        return 1

    for cmd, label, shell in candidates:
        if try_compile(cmd, label, shell=shell):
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
