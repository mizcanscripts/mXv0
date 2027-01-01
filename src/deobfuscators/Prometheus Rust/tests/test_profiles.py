"""Tests for conservative, automatic preset-family hints."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from prom_deobf import classify_preset, deobfuscate  # noqa: E402


class PresetProfileTests(unittest.TestCase):
    def result_for(self, filename):
        path = ROOT / "samples" / filename
        text = path.read_bytes().decode("latin-1")
        return text, deobfuscate(text)

    def test_explicit_comment_tag_is_reported_as_exact(self):
        source = "-- preset: Strong\nprint('x')\n"
        report = classify_preset(source, deobfuscate(source))
        self.assertTrue(report["exact"])
        self.assertEqual(report["preset"], "Strong")
        self.assertEqual(report["method"], "explicit metadata")

    def test_vm_only_presets_are_reported_as_ambiguous_candidates(self):
        reports = []
        for name in ("demo.cff.lua", "demo.vmify.lua"):
            source, result = self.result_for(name)
            report = classify_preset(source, result)
            self.assertFalse(report["exact"])
            self.assertEqual(report["candidates"], ["Cff", "Vmify"])
            reports.append(report["profile"])
        self.assertEqual(reports[0], reports[1])

    def test_layered_medium_and_strong_are_reported_as_candidates(self):
        for name in ("demo.medium.lua", "demo.strong.lua", "demo-luau.strong.luau"):
            source, result = self.result_for(name)
            report = classify_preset(source, result)
            self.assertFalse(report["exact"])
            self.assertEqual(report["candidates"], ["Medium", "Strong"])
            self.assertIn("layered VM", report["profile"])

    def test_weak_and_minify_profiles_are_cautious(self):
        source, result = self.result_for("demo.weak.lua")
        weak = classify_preset(source, result)
        self.assertIn("Weak", weak["candidates"])
        self.assertFalse(weak["exact"])

        source, result = self.result_for("demo.minify.lua")
        minimal = classify_preset(source, result)
        self.assertIn("Minify", minimal["candidates"])
        self.assertFalse(minimal["exact"])
        self.assertIn("plain", minimal["profile"])


if __name__ == "__main__":
    unittest.main()
