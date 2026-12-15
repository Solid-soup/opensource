"""Dependency-free cross-stage review receipt contract tests (no browser or network)."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MATRIX = load("receipt_matrix", ROOT / "tools/release_candidate_matrix.py")
EXPORT = load("receipt_export", ROOT / "apps/workbench/export_web13_review_receipt.py")
RENDER = load("receipt_render", ROOT / "apps/workbench/render_web13_evidence_summary.py")
FIX = load("receipt_fixture", ROOT / "apps/workbench/tests/test_rc02_review_receipt.py")
SHA = FIX.SHA
URL = "https://github.com/Solid-soup/opensource/actions/runs/123456"


class IngestionContract(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.raw = FIX.fixture()
        self.good = EXPORT.export_receipt(self.raw, SHA, "chromium", "123456")

    def matrix_status(self, path):
        return MATRIX.browser_matrix(SHA, {"chromium": path}, {"chromium": URL}, RENDER.validated)[
            "chromium"
        ]["status"]

    def artifact(self, text, compression=zipfile.ZIP_DEFLATED):
        path = self.root / "artifact.zip"
        with zipfile.ZipFile(path, "w", compression=compression) as z:
            z.writestr(MATRIX.RECEIPT_MEMBER, text)
        return path

    def test_canonical_json_and_zip(self):
        raw = json.dumps(self.good)
        path = self.root / "valid.json"
        path.write_text(raw, encoding="utf-8")
        self.assertEqual(self.matrix_status(path), "RECEIPT_VALID_REVIEW_REQUIRED")
        for compression in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            path = self.artifact(raw, compression)
            self.assertEqual(self.matrix_status(path), "RECEIPT_VALID_REVIEW_REQUIRED")

    def test_exporter_rejects_noncanonical_run_ids(self):
        for run in ("01", "000123", "", "0", "１２３", "-1", 123):
            with self.subTest(run=run):
                with self.assertRaises(ValueError):
                    EXPORT.export_receipt(self.raw, SHA, "chromium", run)

    def test_duplicate_top_level_and_nested_rejected_by_all_stages(self):
        for suffix in ('"browser":"firefox","browser":"chromium"', '"metadata":{"x":1,"x":2}', '"extra":NaN'):
            raw = json.dumps(self.good)[:-1] + "," + suffix + "}"
            path = self.root / "bad.json"
            path.write_text(raw, encoding="utf-8")
            self.assertEqual(self.matrix_status(path), "NOT_VERIFIED")
            self.assertEqual(self.matrix_status(self.artifact(raw)), "NOT_VERIFIED")
            self.assertNotEqual(RENDER.main([str(path)]), 0)
            output = self.root / "out.json"
            args = [
                str(path),
                str(output),
                "--expected-commit",
                SHA,
                "--expected-browser",
                "chromium",
                "--run-id",
                "123456",
            ]
            self.assertNotEqual(EXPORT.main(args), 0)
            self.assertFalse(output.exists())

    def test_extra_compression_refused(self):
        path = self.artifact(json.dumps(self.good), zipfile.ZIP_BZIP2)
        self.assertEqual(self.matrix_status(path), "NOT_VERIFIED")

    def test_encrypted_flag_refused(self):
        path = self.artifact(json.dumps(self.good), zipfile.ZIP_STORED)
        data = bytearray(path.read_bytes())
        local = data.index(b"PK\x03\x04")
        center = data.index(b"PK\x01\x02")
        data[local + 6] |= 1
        data[center + 8] |= 1
        path.write_bytes(data)
        self.assertEqual(self.matrix_status(path), "NOT_VERIFIED")

    def test_corrupt_zip_refused(self):
        path = self.artifact(json.dumps(self.good), zipfile.ZIP_STORED)
        data = bytearray(path.read_bytes())
        offset = data.index(b"PK\x03\x04")
        name_len = int.from_bytes(data[offset + 26 : offset + 28], "little")
        extra_len = int.from_bytes(data[offset + 28 : offset + 30], "little")
        data[offset + 30 + name_len + extra_len] ^= 1
        path.write_bytes(data)
        self.assertEqual(self.matrix_status(path), "NOT_VERIFIED")

    def test_deep_json_is_refused_not_crash(self):
        path = self.root / "deep.json"
        path.write_text('{"extra":' + "[" * 2000 + "0" + "]" * 2000 + "}", encoding="utf-8")
        self.assertEqual(self.matrix_status(path), "NOT_VERIFIED")

    def test_oversize_raw_is_refused(self):
        path = self.root / "big.json"
        path.write_bytes(b"x" * (MATRIX.MAX_RECEIPT_BYTES + 1))
        self.assertEqual(self.matrix_status(path), "NOT_VERIFIED")


if __name__ == "__main__":
    unittest.main()
