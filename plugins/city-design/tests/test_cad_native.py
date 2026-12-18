"""Portable regression tests. These never start an installed copy of AutoCAD."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cad_native as cad
from project_tools import create_project

SAMPLE = ROOT / "examples/cad-plan.json"


class CADChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "input.dwg"
        self.source.write_bytes(b"synthetic fixture")
        self.out = self.root / "new output"
        self.cli = argparse.ArgumentParser()
        cad.configure(self.cli)

    def edit(self, edits):
        return cad.plan(dict(unit="mm", source_sha256=cad.digest(self.source), edits=edits), True)

    def test_example_dry_run_no_console(self):
        with patch.object(cad, "native") as start:
            result = cad.run(
                self.cli.parse_args(["create", "--input", str(SAMPLE), "--output", str(self.out)])
            )
            start.assert_not_called()
        self.assertEqual(result["status"], "PLAN_ONLY")
        self.assertEqual(result["operations"], 4)
        self.assertFalse(self.out.exists())

    def test_sample_building_scene(self):
        demo = self.root / "demo"
        create_project(demo, demo=True)
        objects = cad.plan(json.loads((demo / "inputs/scene.json").read_text(encoding="utf-8")))[
            "entities"
        ]
        self.assertEqual(len(objects), 49)
        self.assertEqual(sum(o["type"] == "TEXT" for o in objects), 4)
        self.assertEqual(max(o.get("z", 0) for o in objects), 33)

    def test_reject_unsafe_or_invalid_input(self):
        circle = dict(type="CIRCLE", radius=1, center=[2, 3])
        for bad in (
            dict(circle, radius=float("nan")),
            dict(circle, layer='x"\n(quit)'),
            dict(circle, layer="楼层|文字"),
            dict(circle, cmd="quit"),
            dict(type="LWPOLYLINE", points=[[0, 0], [1, 2]], closed=True),
            dict(type="TEXT", height=1, at=[0, 0], text="x\n(quit)"),
        ):
            with self.assertRaises(ValueError):
                cad.entity(bad)
        with self.assertRaises(ValueError):
            self.edit([dict(handle="ff", delete=True), dict(handle="FF", move=[1, 0])])
        with self.assertRaises(ValueError):
            self.edit([dict(handle="ab", delete=1)])

    def test_inspect_code_page_and_incomplete_result(self):
        path = self.root / "audit.txt"
        body = "CODEPAGE|ANSI_936\nDWG|before.dwg|4\nLAYER|建筑标注\nOBJ|A|TEXT|建筑标注\nNORMAL|0|0|1\nP|1|2|0\nTEXT|90|共享工作室 01\n"
        path.write_bytes((body + "END|1\n").encode("gbk"))
        self.assertEqual(
            cad.read_audit(path, "before.dwg")["entities"]["A"]["text"], "共享工作室 01"
        )
        with self.assertRaises(ValueError):
            cad.read_audit(path, "other.dwg")
        path.write_bytes(body.encode("gbk"))
        with self.assertRaises(ValueError):
            cad.read_audit(path, "before.dwg")

    def test_edit_exact_handles_keeps_neighbors(self):
        o = cad.expected(cad.entity(dict(type="CIRCLE", radius=2, center=[1, 2])))
        before = {"layers": ["0"], "entities": {"A": o, "B": dict(type="INSERT", layer="0")}}
        job = self.edit([dict(handle="a", move=[1, 3], layer="家具", radius=3)])
        _, want, _ = cad.instructions(job, before)
        self.assertEqual(want["A"]["points"], [[2, 5, 0]])
        self.assertEqual(want["A"]["radius"], 3)
        self.assertEqual(want["A"]["layer"], "家具")
        self.assertEqual(want["B"], before["entities"]["B"])
        self.assertEqual(o["points"], [[1, 2, 0]])
        for row in (
            dict(handle="A", text="wrong type"),
            dict(handle="B", delete=True),
            dict(handle="FF", move=[1, 1]),
        ):
            with self.assertRaises(ValueError):
                cad.instructions(self.edit([row]), before)

    def test_old_hash_blocks_before_launch(self):
        req = self.root / "edit.json"
        req.write_text(json.dumps(self.edit([dict(handle="A", delete=True)])), encoding="utf-8")
        self.source.write_bytes(b"changed")
        with patch.object(cad, "native") as native, self.assertRaisesRegex(ValueError, "Stale"):
            cad.run(
                self.cli.parse_args(
                    [
                        "edit",
                        "--source",
                        str(self.source),
                        "--input",
                        str(req),
                        "--execute",
                        "--output",
                        str(self.out),
                    ]
                )
            )
        native.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_audit_isolated_even_if_host_writes(self):
        def touch(core, root, stage, script, snapshot, timeout):
            snapshot.write_bytes(b"host change")
            (root / "before.txt").write_bytes(b"CODEPAGE|UTF-8\nDWG|before.dwg|4\nLAYER|0\nEND|0\n")

        with patch.object(cad, "native", side_effect=touch):
            self.assertEqual(cad.audit(None, self.root, "before", self.source, 10)["entities"], {})
        self.assertEqual(self.source.read_bytes(), b"synthetic fixture")

    def test_block_overwrite_and_timeout_replay(self):
        args = self.cli.parse_args(
            ["create", "--input", str(SAMPLE), "--output", str(self.out), "--execute"]
        )
        with (
            patch.object(cad, "discover", return_value=self.source),
            patch.object(
                cad, "native", side_effect=subprocess.TimeoutExpired("fixture", 1)
            ) as start,
        ):
            with self.assertRaisesRegex(RuntimeError, "TIMEOUT_UNCERTAIN"):
                cad.run(args)
            with self.assertRaises(FileExistsError):
                cad.run(args)
            self.assertEqual(start.call_count, 1)
        report = json.loads((self.out / "verification.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "TIMEOUT_UNCERTAIN")
        self.assertFalse((self.out / "design.dwg").exists())

    def test_wrong_reopened_geometry_blocks_delivery(self):
        def mock_run(core, root, stage, script, source, timeout):
            if stage == "write":
                (root / "design.dwg").write_bytes(b"sample")
                (root / "created.txt").write_bytes(b"A\nB\nC\nD\n")

        intended = cad.plan(json.loads(SAMPLE.read_text(encoding="utf-8")))["entities"]
        result = {h: cad.expected(obj) for h, obj in zip("ABCD", intended)}
        result["C"]["radius"] += 10
        audit = dict(insunits=4, layers=["0"] + [obj["layer"] for obj in intended], entities=result)
        args = self.cli.parse_args(
            ["create", "--input", str(SAMPLE), "--output", str(self.out), "--execute"]
        )
        with (
            patch.object(cad, "discover", return_value=self.source),
            patch.object(cad, "native", side_effect=mock_run),
            patch.object(cad, "audit", return_value=audit),
            self.assertRaisesRegex(ValueError, "mismatch on handle"),
        ):
            cad.run(args)
        self.assertFalse((self.out / "design.dwg").exists())
