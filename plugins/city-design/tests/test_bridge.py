"""Bridge landing measurement tests using only synthetic inputs."""

import json
from pathlib import Path
import subprocess
import sys
import unittest
import tempfile

ROOT = Path(__file__).resolve().parents[1] / "skills/sketchup-component-system"


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/bridge.json").read_text(encoding="utf-8"))

    def evaluate(self, code):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "in.json"
            original = json.dumps(self.data)
            path.write_text(original, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts/check_bridge.py"), str(path)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            return json.loads(proc.stdout)

    def test_two_orthogonal_ends(self):
        self.assertEqual(self.evaluate(0)["status"], "WITHIN_INPUT_LIMITS")

    def test_second_end_wrong_height_and_direction(self):
        b = self.data["ends"]["B"]["bridge"]
        b["center_mm"][2] -= 80
        b["outward_xy"] = [0, -1]
        ends = self.evaluate(1)["ends"]
        self.assertEqual(ends["A"]["failures"], [])
        self.assertEqual(ends["B"]["failures"], ["z", "direction"])
        self.assertEqual(ends["B"]["delta_z_mm"], -80)

    def test_lateral_offset_reduces_effective_width(self):
        self.data["ends"]["B"]["bridge"]["center_mm"][0] += 300
        end = self.evaluate(1)["ends"]["B"]
        self.assertEqual(end["projected_clear_mm"], 1500)
        self.assertEqual(end["failures"], ["xy", "projected_width"])

    def test_incomplete_evidence(self):
        for key, field, bad in [
            (self.data, "unit", "m"),
            (self.data["criteria"], "source", ""),
            (self.data["ends"]["A"]["bridge"], "outward_xy", [0, 0]),
            (self.data["ends"]["A"]["landing"], "clear_width_mm", None),
            (self.data["criteria"], "max_z_mm", float("nan")),
        ]:
            old = key[field]
            key[field] = bad
            self.assertEqual(self.evaluate(2)["status"], "UNRESOLVED")
            key[field] = old
        del self.data["ends"]["B"]
        self.assertEqual(self.evaluate(2)["status"], "UNRESOLVED")
