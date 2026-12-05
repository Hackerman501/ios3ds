"""Host test of the shim's PL080/CSND/I2C emulation (kernel/shim/audio.c built
with -DAUD_HOST_TEST against tools/ios3ds-audio/tests/test_audio.c)."""
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _msys2_cc_env():
    """Return environment dict with TMPDIR set for MSYS2 GCC on Windows.
    MSYS2 GCC tries to write temp files to Windows paths like
    /home/Paul/AppData/Local/Temp/ which don't exist in the MSYS2 filesystem.
    Also ensures the MSYS2 paths are in PATH so GCC can find its headers/libs.
    """
    env = os.environ.copy()
    # Detect MSYS2: check for MSYSTEM env var or if /etc/msystem exists
    if os.environ.get("MSYSTEM") or os.path.exists("/etc/msystem"):
        # Use /tmp which exists in MSYS2
        env["TMPDIR"] = "/tmp"
        env["TEMP"] = "/tmp"
        env["TMP"] = "/tmp"
        # Ensure MSYS2 paths are in PATH for GCC to find headers/libs
        msys2_paths = [
            r"C:\devkitPro\msys2\usr\bin",
            r"C:\devkitPro\msys2\mingw64\bin",
        ]
        for p in msys2_paths:
            if p not in env["PATH"]:
                env["PATH"] = p + os.pathsep + env["PATH"]
    return env


def _has_working_cc():
    """Check if 'cc' can actually compile a simple program."""
    if not shutil.which("cc"):
        return False
    env = _msys2_cc_env()
    try:
        subprocess.run(["cc", "-c", "-xc", "-"], input="#include <stdint.h>\nint main(){}",
                       capture_output=True, check=True, env=env, timeout=10)
        return True
    except Exception:
        return False


@unittest.skipUnless(_has_working_cc(), "no working host C compiler")
class AudioEmulation(unittest.TestCase):
    def test_host(self):
        with tempfile.TemporaryDirectory() as td:
            exe = os.path.join(td, "test_audio")
            subprocess.run(["cc", "-O1", "-Wall", "-Wextra", "-Werror", "-DAUD_HOST_TEST",
                            "-I" + os.path.join(ROOT, "boot", "common"),
                            "-I" + os.path.join(ROOT, "kernel", "shim"),
                            os.path.join(ROOT, "kernel", "shim", "audio.c"),
                            os.path.join(ROOT, "tools", "ios3ds-audio", "tests", "test_audio.c"),
                            "-o", exe], check=True, env=_msys2_cc_env())
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.strip().endswith("ok"), r.stdout)


if __name__ == "__main__":
    unittest.main()
