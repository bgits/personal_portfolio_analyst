#!/usr/bin/env python3
"""Synthetic tests for validate_positions_export.py."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

import validate_positions_export as validator

SYNTHETIC_EXPORT = """Synthetic preamble
Symbol,Description,Quantity,Last Price,Current Value,Cost Basis Total,Security Type,Price Date
AAA,Synthetic holding,10,$12.00,$120.00,$100.00,Stock,07/10/2026
BBB,Synthetic cash,50,$1.00,$50.00,$50.00,Cash,07/10/2026
"""


class ValidatePositionsExportTests(unittest.TestCase):
    def test_ready_export_emits_only_minimized_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic_positions.csv"
            path.write_text(SYNTHETIC_EXPORT, encoding="utf-8")
            path.chmod(0o600)
            diagnostics, status = validator.validate(path)

        self.assertEqual(status, 0)
        self.assertEqual(diagnostics["status"], "ready")
        self.assertEqual(diagnostics["holding_count"], 2)
        serialized = json.dumps(diagnostics)
        self.assertNotIn("AAA", serialized)
        self.assertNotIn("120.00", serialized)
        self.assertNotIn(str(path), serialized)

    def test_insecure_mode_blocks_without_echoing_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "positions.csv"
            path.write_text(SYNTHETIC_EXPORT, encoding="utf-8")
            path.chmod(0o644)
            diagnostics, status = validator.validate(path)

        self.assertEqual(status, 2)
        self.assertEqual(diagnostics["status"], "blocked")
        self.assertFalse(diagnostics["private_file_mode"])
        self.assertNotIn(str(path), json.dumps(diagnostics))

    def test_input_inside_repository_is_rejected(self) -> None:
        diagnostics, status = validator.validate(validator.ROOT / "positions.csv")

        self.assertEqual(status, 2)
        self.assertEqual(
            diagnostics,
            {
                "status": "error",
                "error": "positions_input_must_be_outside_repository_or_under_private",
            },
        )

    def test_cli_does_not_echo_customer_rows(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "positions.csv"
            path.write_text(SYNTHETIC_EXPORT, encoding="utf-8")
            path.chmod(0o600)
            stdout = io.StringIO()
            old_stdout = validator.sys.stdout
            try:
                validator.sys.stdout = stdout
                result = validator.main([str(path)])
            finally:
                validator.sys.stdout = old_stdout

        self.assertEqual(result, 0)
        self.assertNotIn("Synthetic holding", stdout.getvalue())
        self.assertNotIn("120.00", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
