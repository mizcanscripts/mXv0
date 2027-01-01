import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "Potatohook"))
from deobfuscator import analyze_sample, extract_outer_payload

SAMPLES = Path(__file__).resolve().parent / "samples"


class PotatohookLayerTests(unittest.TestCase):
    def test_all_four_wrappers_and_nested_vms(self):
        expected = {
            "sample_obf.lua (1).txt": {
                "inner_size": 58560,
                "base85_len": 73200,
                "payload_sum": "adf13676",
                "payload_len": 8646,
                "instructions": 288,
                "reachable": 274,
            },
            "script_obf.lua (6).txt": {
                "inner_size": 30755,
                "base85_len": 38444,
                "payload_sum": "db309852",
                "payload_len": 869,
                "instructions": 25,
                "reachable": 5,
            },
            "script_obf.lua (7).txt": {
                "inner_size": 32617,
                "base85_len": 40772,
                "payload_sum": "eb8d899d",
                "payload_len": 1400,
                "instructions": 41,
                "reachable": 5,
            },
            "script_obf.lua (8).txt": {
                "inner_size": 32307,
                "base85_len": 40384,
                "payload_sum": "774db837",
                "payload_len": 1319,
                "instructions": 39,
                "reachable": 10,
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for filename, facts in expected.items():
                with self.subTest(filename=filename):
                    sample = SAMPLES / filename
                    outer = extract_outer_payload(sample.read_bytes().decode("latin-1"))
                    self.assertEqual(len(outer["inner_bytes"]), facts["inner_size"])
                    self.assertEqual(outer["encoded_chars"], facts["base85_len"])

                    report = analyze_sample(sample, out)
                    nested = report["inner_swiftnoob"]
                    proto = nested["prototypes"][0]
                    devirt = report["devirtualization"][0]
                    self.assertEqual(nested["payload_checksum"], facts["payload_sum"])
                    self.assertEqual(nested["payload_len"], facts["payload_len"])
                    self.assertEqual(len(proto["instructions"]), facts["instructions"])
                    self.assertEqual(devirt["reachable_instruction_count"], facts["reachable"])
                    self.assertTrue(devirt["terminated_by_return"])
                    self.assertIsNone(devirt["unsupported_reachable_instruction"])
                    self.assertEqual(len(report["bounded_mock"]), 1)
                    self.assertTrue((out / report["artifacts"]["recovered_lua"]).is_file())
                    self.assertTrue((out / report["artifacts"]["payload_bin"]).is_file())

    def test_recovered_source_meaning(self):
        expected_snippets = {
            "sample_obf.lua (1).txt": [
                'local folder = Instance.new("Folder")',
                'folder.Name = "PartStorm"',
                'for i = 1, 20, 1 do',
                'part.Parent = folder',
            ],
            "script_obf.lua (6).txt": ['print("Hello World, Done Bro")'],
            "script_obf.lua (7).txt": [r'print("\240\159\144\190 Successfully Spawned Dog")'],
            "script_obf.lua (8).txt": ['local VMs = "VM Bro Lol Sorry Fake"', 'print(VMs)'],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for filename, snippets in expected_snippets.items():
                with self.subTest(filename=filename):
                    report = analyze_sample(SAMPLES / filename, out)
                    recovered = (out / report["artifacts"]["recovered_lua"]).read_text(encoding="utf-8")
                    for snippet in snippets:
                        self.assertIn(snippet, recovered)
            large = analyze_sample(SAMPLES / "sample_obf.lua (1).txt", out / "mock")
            mock = large["bounded_mock"][0]
        self.assertEqual(mock["output"], ["spawned\t20\tparts"])
        self.assertEqual(mock["effects"]["parts_parented_to_folder"], 20)
        self.assertTrue(mock["effects"]["folder_parented_to_workspace"])


if __name__ == "__main__":
    unittest.main()
