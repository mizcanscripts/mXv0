"""Standalone smoke tests for the bundled Luraph v14.9 entrypoint."""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
ENTRYPOINT = PACKAGE_ROOT / "deobfuscator.py"
BUNDLED_RUNTIME = PACKAGE_ROOT / "_engine" / "bin" / "luau"
SUPPORTED_LINUX_ARCHES = {"x86_64", "amd64", "aarch64", "arm64"}


class UnicodeChunkKeyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(PACKAGE_ROOT / "_engine"))
        import harness
        from obfuscators.luraph_v14_9 import devirt
        cls.harness = harness
        cls.devirt = devirt

    def test_em_dash_key_uses_utf8_bytes_and_byte_length(self):
        source = 'print("em dash —")'
        raw = source.encode("utf-8")
        h = 0
        for b in raw:
            h = (h * 31 + b) % 2147483648
        expected = "%d_%d" % (len(raw), h)
        self.assertEqual(self.harness.chunk_key(source), expected)
        self.assertEqual(self.devirt.chunk_key(source), expected)

    def test_latin1_byte_text_remains_byte_exact(self):
        source = 'print("é")'
        raw = source.encode("latin-1")
        h = 0
        for b in raw:
            h = (h * 31 + b) % 2147483648
        self.assertEqual(self.harness.chunk_key(source), "%d_%d" % (len(raw), h))
        self.assertEqual(self.devirt.chunk_key(source), "%d_%d" % (len(raw), h))


@unittest.skipUnless(
    os.name == "posix" and platform.machine().lower() in SUPPORTED_LINUX_ARCHES
    and BUNDLED_RUNTIME.is_file(),
    "the bundled Luau runtime smoke test targets supported Linux architectures",
)
class StandaloneEngineSmokeTest(unittest.TestCase):
    def test_behavior_trace_runs_from_an_unrelated_working_directory(self):
        with tempfile.TemporaryDirectory(prefix="luraph-v149-test-") as tmp:
            work = Path(tmp)
            source = work / "tiny_v149.lua"
            output = work / "tiny_v149.out.lua"
            source.write_text(
                "-- This file was protected using Luraph Obfuscator v14.9 "
                "[https://lura.ph/]\n"
                'print("standalone v14.9 smoke — test")\n',
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    str(ENTRYPOINT),
                    str(source),
                    "-o",
                    str(output),
                    "--no-devirt",
                    "--no-credit",
                    "--no-tidy",
                    "--timeout",
                    "20",
                    "--budget",
                    "2",
                ],
                cwd=work,
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(output.is_file(), result.stderr)
            self.assertIn('print("standalone v14.9 smoke — test")', output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
