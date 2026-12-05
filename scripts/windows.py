#!/usr/bin/env python3
"""Windows / MSYS2 / WSL detection utilities.

This module provides functions to detect the current platform and environment,
useful for skipping tests or adjusting behavior on Windows.

Usage:
    from scripts import windows

    if windows.is_windows():
        print("Running on Windows")

    if windows.is_msys2():
        print("Running in MSYS2")

    if windows.is_wsl():
        print("Running in WSL")

    if windows.has_host_compiler():
        print("Host C compiler available")
"""

import os
import platform
import shutil
import subprocess
import sys


def _get_platform_system():
    """Get the platform system, normalizing for MSYS2."""
    system = platform.system()
    # MSYS2 reports as "MSYS_NT-10.0" or similar
    if system.startswith("MSYS") or system.startswith("MINGW"):
        return "Windows"
    return system


def is_windows():
    """Return True if running on Windows (native, MSYS2, or WSL)."""
    system = _get_platform_system()
    if system == "Windows":
        return True
    # Check for WSL
    if system == "Linux" and is_wsl():
        return True
    return False


def is_msys2():
    """Return True if running in MSYS2 environment."""
    system = platform.system()
    return system.startswith("MSYS") or system.startswith("MINGW")


def is_wsl():
    """Return True if running in WSL (Windows Subsystem for Linux)."""
    # Check environment variables first (WSL 2) - more reliable and no file I/O
    if "WSL_DISTRO_NAME" in os.environ or "WSL_INTEROP" in os.environ:
        return True
    # Check /proc/version for WSL signature (WSL 1)
    try:
        with open("/proc/version", "r") as f:
            content = f.read().lower()
            return "microsoft" in content or "wsl" in content
    except (OSError, IOError):
        pass
    return False


def is_cygwin():
    """Return True if running in Cygwin."""
    return platform.system().startswith("CYGWIN")


def is_unix_like():
    """Return True if running in a Unix-like environment (Linux, macOS, *BSD, WSL)."""
    system = _get_platform_system()
    return system in ("Linux", "Darwin", "FreeBSD", "OpenBSD", "NetBSD")


def get_environment_name():
    """Return a human-readable environment name."""
    if is_msys2():
        return "MSYS2"
    if is_wsl():
        return "WSL"
    if is_cygwin():
        return "Cygwin"
    system = _get_platform_system()
    if system == "Windows":
        return "Windows (native)"
    return system


def has_host_compiler():
    """Return True if a host C compiler (cc, gcc, or clang) is available."""
    # Check common compiler names
    for compiler in ("cc", "gcc", "clang"):
        if shutil.which(compiler):
            # Verify it actually works
            try:
                result = subprocess.run(
                    [compiler, "--version"],
                    capture_output=True,
                    timeout=5
                )
                if result.returncode == 0:
                    return True
            except (subprocess.SubprocessError, OSError):
                continue
    return False


def get_host_compiler():
    """Return the path to a working host C compiler, or None."""
    for compiler in ("cc", "gcc", "clang"):
        path = shutil.which(compiler)
        if path:
            try:
                result = subprocess.run(
                    [compiler, "--version"],
                    capture_output=True,
                    timeout=5
                )
                if result.returncode == 0:
                    return path
            except (subprocess.SubprocessError, OSError):
                continue
    return None


def should_skip_host_compiler_tests():
    """Return True if host compiler tests should be skipped.

    This is the case on Windows (native, MSYS2) when no compiler is available,
    or when explicitly requested via environment variable.
    """
    # Allow explicit override
    if os.environ.get("IOS3DS_FORCE_HOST_TESTS", "").lower() in ("1", "true", "yes", "on"):
        return False
    if os.environ.get("IOS3DS_SKIP_HOST_TESTS", "").lower() in ("1", "true", "yes", "on"):
        return True

    # On native Windows, skip unless compiler explicitly available
    if _get_platform_system() == "Windows" and not (is_msys2() or is_wsl()):
        return not has_host_compiler()

    # On MSYS2, skip if no compiler
    if is_msys2():
        return not has_host_compiler()

    # On WSL, usually have gcc, but check anyway
    if is_wsl():
        return not has_host_compiler()

    # On Unix-like systems, assume compiler is available
    return False


def get_make_jobs():
    """Return the recommended number of parallel make jobs."""
    try:
        return os.cpu_count() or 1
    except NotImplementedError:
        return 1


# Backwards compatibility
def is_windows_platform():
    """Deprecated: use is_windows() instead."""
    return is_windows()


if __name__ == "__main__":
    import json
    info = {
        "platform": platform.system(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "is_windows": is_windows(),
        "is_msys2": is_msys2(),
        "is_wsl": is_wsl(),
        "is_cygwin": is_cygwin(),
        "is_unix_like": is_unix_like(),
        "environment": get_environment_name(),
        "has_host_compiler": has_host_compiler(),
        "host_compiler": get_host_compiler(),
        "should_skip_host_compiler_tests": should_skip_host_compiler_tests(),
        "make_jobs": get_make_jobs(),
    }
    print(json.dumps(info, indent=2))