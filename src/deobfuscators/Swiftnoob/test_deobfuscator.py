import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deobfuscator import bounded_mock, decode_sample, devirtualize_linear

PROJECT_ROOT = Path(__file__).resolve().parents[1]
UPLOADS = PROJECT_ROOT / "samples"
if not UPLOADS.exists():
    UPLOADS = Path(__file__).resolve().parents[2] / "uploads"


class SwiftNoobSamplesTest(unittest.TestCase):
    def test_sample_one_checksum_decode_and_mock(self):
        result = decode_sample(UPLOADS / "script_obf.lua (1).txt")
        self.assertEqual(result["payload_checksum"], "93eab2a2")
        self.assertEqual(result["header"], 1)
        self.assertEqual(result["prototype_count"], 1)
        proto = result["prototypes"][0]
        self.assertEqual(len(proto["instructions"]), 52)
        recovered = devirtualize_linear(proto)
        self.assertEqual(
            recovered["source"],
            'print("you\'ve successfully deobfuscated it, feel free to make a deobfuscator")\n',
        )
        self.assertEqual(recovered["reachable_instruction_count"], 5)
        self.assertTrue(recovered["terminated_by_return"])
        self.assertIsNone(recovered["unsupported_reachable_instruction"])
        mock = bounded_mock(proto)
        self.assertEqual(mock["steps"], 5)
        self.assertEqual(mock["output"], [proto["constants"][1]["value"]])

    def test_sample_two_checksum_and_reachable_prefix(self):
        result = decode_sample(UPLOADS / "script_obf.lua.txt")
        self.assertEqual(result["payload_checksum"], "d4caecb9")
        self.assertEqual(result["header"], 1)
        proto = result["prototypes"][0]
        self.assertEqual(len(proto["instructions"]), 48)
        self.assertEqual([i["opcode"] for i in proto["instructions"][:5]], [10, 16, 0, 13, 14])
        recovered = devirtualize_linear(proto)
        self.assertEqual(recovered["reachable_instruction_count"], 5)
        self.assertTrue(recovered["terminated_by_return"])
        self.assertIsNone(recovered["unsupported_reachable_instruction"])
        mock = bounded_mock(proto)
        self.assertEqual(mock["steps"], 5)
        self.assertEqual(mock["output"], [proto["constants"][1]["value"]])

    def test_three_new_straight_line_samples(self):
        expected = {
            "script_obf.lua (2).txt": ("ac070db0", 'print("Hey, Its Me Its Verity")\n'),
            "script_obf.lua (3).txt": ("5abd2a12", 'print("Ask Me Anything")\n'),
            "script_obf.lua (4).txt": ("6f2601cd", 'print("I Know About A Million Things")\n'),
        }
        for filename, (checksum, source) in expected.items():
            with self.subTest(filename=filename):
                result = decode_sample(UPLOADS / filename)
                proto = result["prototypes"][0]
                recovered = devirtualize_linear(proto)
                self.assertEqual(result["payload_checksum"], checksum)
                self.assertEqual(recovered["source"], source)
                self.assertEqual(recovered["reachable_instruction_count"], 5)
                self.assertEqual(bounded_mock(proto)["output"], [proto["constants"][1]["value"]])

    def test_sample_five_marked_stack_value(self):
        result = decode_sample(UPLOADS / "script_obf.lua (5).txt")
        proto = result["prototypes"][0]
        recovered = devirtualize_linear(proto)
        self.assertEqual(result["payload_checksum"], "f661ed2f")
        self.assertEqual(recovered["source"], 'local VERITY = "I\'ll Do Everything"\nprint(VERITY)\n')
        self.assertIsNone(recovered["unsupported_reachable_instruction"])
        self.assertEqual(bounded_mock(proto)["output"], ["I'll Do Everything"])

    def test_larger_roblox_sample_devirtualizes_with_fake_world(self):
        result = decode_sample(UPLOADS / "sample_obf.lua.txt")
        proto = result["prototypes"][0]
        recovered = devirtualize_linear(proto)
        self.assertEqual(result["payload_checksum"], "7c75c4b6")
        self.assertEqual(len(proto["instructions"]), 313)
        self.assertIsNone(recovered["unsupported_reachable_instruction"])
        self.assertIn("for i = 1, 20, 1 do", recovered["source"])
        self.assertIn("part.Parent = folder", recovered["source"])
        mock = bounded_mock(proto)
        self.assertEqual(mock["output"], ["spawned\t20\tparts"])
        self.assertEqual(mock["effects"]["instances_created"], 21)
        self.assertEqual(mock["effects"]["parts_parented_to_folder"], 20)
        self.assertTrue(mock["effects"]["folder_parented_to_workspace"])


if __name__ == "__main__":
    unittest.main()
