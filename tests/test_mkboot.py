"""Host tests for the boot image builders."""
import os
import struct
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import mkboot  # noqa: E402


class StereoGpuPartTests(unittest.TestCase):
    def test_patches_the_linker_symbol_not_another_matching_word(self):
        gpu = bytearray(16)
        struct.pack_into("<I", gpu, 4, mkboot.GX_VA)
        struct.pack_into("<I", gpu, 12, mkboot.GX_VA)  # unrelated matching data

        patched = mkboot.stereo_gpu_part(gpu, 4)

        self.assertEqual(struct.unpack_from("<I", patched, 4)[0], mkboot.GX_VA + mkboot.PDC0_OFF)
        self.assertEqual(struct.unpack_from("<I", patched, 12)[0], mkboot.GX_VA)
        self.assertEqual(struct.unpack_from("<I", gpu, 4)[0], mkboot.GX_VA)

    def test_rejects_invalid_literal_offsets(self):
        for offset in (-4, 2, 16):
            with self.subTest(offset=offset), self.assertRaises(SystemExit):
                mkboot.stereo_gpu_part(bytearray(16), offset)

    def test_rejects_an_unexpected_literal_value(self):
        with self.assertRaises(SystemExit):
            mkboot.stereo_gpu_part(bytearray(16), 4)


if __name__ == "__main__":
    unittest.main()
