#!/usr/bin/env python3
"""Tests for the Windows/MSYS2/WSL detection module (scripts/windows.py)."""
import os
import platform
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import windows  # noqa: E402


class TestWindowsDetection(unittest.TestCase):
    """Test the Windows detection functions."""

    def test_is_windows_returns_bool(self):
        result = windows.is_windows()
        self.assertIsInstance(result, bool)

    def test_is_msys2_returns_bool(self):
        result = windows.is_msys2()
        self.assertIsInstance(result, bool)

    def test_is_wsl_returns_bool(self):
        result = windows.is_wsl()
        self.assertIsInstance(result, bool)

    def test_is_cygwin_returns_bool(self):
        result = windows.is_cygwin()
        self.assertIsInstance(result, bool)

    def test_is_unix_like_returns_bool(self):
        result = windows.is_unix_like()
        self.assertIsInstance(result, bool)

    def test_get_environment_name_returns_str(self):
        result = windows.get_environment_name()
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)

    def test_has_host_compiler_returns_bool(self):
        result = windows.has_host_compiler()
        self.assertIsInstance(result, bool)

    def test_get_host_compiler_returns_str_or_none(self):
        result = windows.get_host_compiler()
        self.assertTrue(result is None or isinstance(result, str))

    def test_should_skip_host_compiler_tests_returns_bool(self):
        result = windows.should_skip_host_compiler_tests()
        self.assertIsInstance(result, bool)

    def test_get_make_jobs_returns_positive_int(self):
        result = windows.get_make_jobs()
        self.assertIsInstance(result, int)
        self.assertGreater(result, 0)

    @mock.patch("platform.system")
    def test_is_windows_native(self, mock_system):
        mock_system.return_value = "Windows"
        self.assertTrue(windows.is_windows())
        self.assertFalse(windows.is_msys2())
        self.assertFalse(windows.is_wsl())

    @mock.patch("platform.system")
    def test_is_msys2_detection(self, mock_system):
        mock_system.return_value = "MSYS_NT-10.0"
        self.assertTrue(windows.is_windows())
        self.assertTrue(windows.is_msys2())
        self.assertFalse(windows.is_wsl())

    @mock.patch("platform.system")
    def test_is_mingw_detection(self, mock_system):
        mock_system.return_value = "MINGW64_NT-10.0"
        self.assertTrue(windows.is_windows())
        self.assertTrue(windows.is_msys2())
        self.assertFalse(windows.is_wsl())

    @mock.patch("platform.system")
    @mock.patch("builtins.open", new_callable=mock.mock_open, read_data="Linux version 5.10.16.3-microsoft-standard-WSL2")
    def test_is_wsl_detection_via_proc(self, mock_open, mock_system):
        mock_system.return_value = "Linux"
        self.assertTrue(windows.is_windows())
        self.assertTrue(windows.is_wsl())
        self.assertFalse(windows.is_msys2())

    @mock.patch("platform.system")
    @mock.patch.dict(os.environ, {"WSL_DISTRO_NAME": "Ubuntu"})
    def test_is_wsl_detection_via_env(self, mock_system):
        mock_system.return_value = "Linux"
        self.assertTrue(windows.is_wsl())

    @mock.patch("platform.system")
    @mock.patch.dict(os.environ, {"WSL_INTEROP": "/run/WSL/123_interop"})
    def test_is_wsl_detection_via_interop(self, mock_system):
        mock_system.return_value = "Linux"
        self.assertTrue(windows.is_wsl())

    @mock.patch("platform.system")
    def test_is_cygwin_detection(self, mock_system):
        mock_system.return_value = "CYGWIN_NT-10.0"
        self.assertTrue(windows.is_cygwin())

    @mock.patch("platform.system")
    def test_is_unix_like_linux(self, mock_system):
        mock_system.return_value = "Linux"
        with mock.patch("builtins.open", side_effect=FileNotFoundError):
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertTrue(windows.is_unix_like())

    @mock.patch("platform.system")
    def test_is_unix_like_darwin(self, mock_system):
        mock_system.return_value = "Darwin"
        self.assertTrue(windows.is_unix_like())

    @mock.patch("platform.system")
    def test_is_unix_like_freebsd(self, mock_system):
        mock_system.return_value = "FreeBSD"
        self.assertTrue(windows.is_unix_like())

    @mock.patch("platform.system")
    def test_get_environment_name_windows_native(self, mock_system):
        mock_system.return_value = "Windows"
        with mock.patch.dict(os.environ, {}, clear=True):
            with mock.patch("builtins.open", side_effect=FileNotFoundError):
                self.assertEqual(windows.get_environment_name(), "Windows (native)")

    @mock.patch("platform.system")
    def test_get_environment_name_msys2(self, mock_system):
        mock_system.return_value = "MSYS_NT-10.0"
        self.assertEqual(windows.get_environment_name(), "MSYS2")

    @mock.patch("platform.system")
    @mock.patch("builtins.open", new_callable=mock.mock_open, read_data="Linux microsoft")
    def test_get_environment_name_wsl(self, mock_open, mock_system):
        mock_system.return_value = "Linux"
        self.assertEqual(windows.get_environment_name(), "WSL")

    @mock.patch("platform.system")
    def test_get_environment_name_cygwin(self, mock_system):
        mock_system.return_value = "CYGWIN_NT-10.0"
        self.assertEqual(windows.get_environment_name(), "Cygwin")

    @mock.patch("platform.system")
    def test_get_environment_name_linux(self, mock_system):
        mock_system.return_value = "Linux"
        with mock.patch("builtins.open", side_effect=FileNotFoundError):
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertEqual(windows.get_environment_name(), "Linux")

    @mock.patch("shutil.which")
    @mock.patch("subprocess.run")
    def test_has_host_compiler_true(self, mock_run, mock_which):
        mock_which.return_value = "/usr/bin/gcc"
        mock_run.return_value.returncode = 0
        self.assertTrue(windows.has_host_compiler())

    @mock.patch("shutil.which")
    def test_has_host_compiler_false(self, mock_which):
        mock_which.return_value = None
        self.assertFalse(windows.has_host_compiler())

    @mock.patch("shutil.which")
    @mock.patch("subprocess.run")
    def test_get_host_compiler(self, mock_run, mock_which):
        mock_which.return_value = "/usr/bin/clang"
        mock_run.return_value.returncode = 0
        result = windows.get_host_compiler()
        self.assertEqual(result, "/usr/bin/clang")

    @mock.patch.object(windows, "has_host_compiler")
    @mock.patch.object(windows, "is_msys2")
    @mock.patch.object(windows, "is_wsl")
    @mock.patch("platform.system")
    def test_should_skip_host_compiler_tests_windows_no_compiler(self, mock_system, mock_wsl, mock_msys2, mock_has_cc):
        mock_system.return_value = "Windows"
        mock_msys2.return_value = False
        mock_wsl.return_value = False
        mock_has_cc.return_value = False
        self.assertTrue(windows.should_skip_host_compiler_tests())

    @mock.patch.object(windows, "has_host_compiler")
    @mock.patch.object(windows, "is_msys2")
    @mock.patch.object(windows, "is_wsl")
    @mock.patch("platform.system")
    def test_should_skip_host_compiler_tests_windows_with_compiler(self, mock_system, mock_wsl, mock_msys2, mock_has_cc):
        mock_system.return_value = "Windows"
        mock_msys2.return_value = False
        mock_wsl.return_value = False
        mock_has_cc.return_value = True
        self.assertFalse(windows.should_skip_host_compiler_tests())

    @mock.patch.object(windows, "has_host_compiler")
    @mock.patch.object(windows, "is_msys2")
    @mock.patch.object(windows, "is_wsl")
    @mock.patch("platform.system")
    def test_should_skip_host_compiler_tests_msys2_no_compiler(self, mock_system, mock_wsl, mock_msys2, mock_has_cc):
        mock_system.return_value = "MSYS_NT-10.0"
        mock_msys2.return_value = True
        mock_wsl.return_value = False
        mock_has_cc.return_value = False
        self.assertTrue(windows.should_skip_host_compiler_tests())

    @mock.patch.object(windows, "has_host_compiler")
    @mock.patch.object(windows, "is_msys2")
    @mock.patch.object(windows, "is_wsl")
    @mock.patch("platform.system")
    def test_should_skip_host_compiler_tests_linux(self, mock_system, mock_wsl, mock_msys2, mock_has_cc):
        mock_system.return_value = "Linux"
        mock_msys2.return_value = False
        mock_wsl.return_value = False
        mock_has_cc.return_value = False
        self.assertFalse(windows.should_skip_host_compiler_tests())

    @mock.patch.dict(os.environ, {"IOS3DS_FORCE_HOST_TESTS": "1"})
    @mock.patch.object(windows, "has_host_compiler")
    def test_should_skip_host_compiler_tests_force_env(self, mock_has_cc):
        mock_has_cc.return_value = False
        self.assertFalse(windows.should_skip_host_compiler_tests())

    @mock.patch.dict(os.environ, {"IOS3DS_SKIP_HOST_TESTS": "1"})
    @mock.patch.object(windows, "has_host_compiler")
    def test_should_skip_host_compiler_tests_skip_env(self, mock_has_cc):
        mock_has_cc.return_value = True
        self.assertTrue(windows.should_skip_host_compiler_tests())


if __name__ == "__main__":
    unittest.main()