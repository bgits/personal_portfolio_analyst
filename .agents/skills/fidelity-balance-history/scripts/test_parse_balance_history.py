#!/usr/bin/env python3
"""Synthetic tests for parse_balance_history.py."""

from __future__ import annotations

import base64
import csv
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import call, patch

import parse_balance_history as parser


def response(rows: list[dict[str, object]]) -> dict[str, object]:
    return {
        "data": {
            "balanceHistory": {
                "balHistoryDetail": {
                    "requestedDateRangeGainLoss": 25,
                    "requestedDateRangeGainLossPct": 2.5,
                    "balances": rows,
                }
            }
        }
    }


class ParseBalanceHistoryTests(unittest.TestCase):
    def test_top_level_response_needs_no_account_metadata(self) -> None:
        payload = {
            "sysMsg": None,
            "balHistoryDetail": {
                "balances": [
                    {"date": "2024-01-02", "value": 1000},
                    {"date": "2024-01-03", "value": 1010},
                ]
            },
        }

        source_type, count, index, rows, reordered = parser.extract(payload)

        self.assertEqual((source_type, count, index, reordered), ("json", 1, 0, False))
        self.assertEqual(len(rows), 2)

    def test_raw_response_writes_account_values_without_returns(self) -> None:
        payload = response(
            [
                {"date": "2024-01-02", "value": 1000},
                {"date": "2024-01-03", "value": "1,010.50"},
                {"date": "2024-01-04", "value": 990},
            ]
        )
        source_type, count, index, rows, reordered = parser.extract(payload)
        self.assertEqual((source_type, count, index, reordered), ("json", 1, 0, False))

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "values.csv"
            parser.write_csv(output, rows, overwrite=False)
            with output.open(newline="", encoding="utf-8") as handle:
                records = list(csv.reader(handle))
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        self.assertEqual(records[0], ["date", "account_value"])
        self.assertNotIn("return", records[0])
        self.assertEqual(records[-1], ["2024-01-04", "990"])

    def test_output_inside_repository_is_rejected(self) -> None:
        with self.assertRaisesRegex(
            parser.ParseError,
            "balance_history_output_must_be_outside_repository_or_under_private",
        ):
            parser.write_csv(
                parser.ROOT / "unsafe-balance-history.csv",
                [(date(2024, 1, 2), 1000.0), (date(2024, 1, 3), 1010.0)],
                overwrite=False,
            )

    def test_har_selects_longest_balance_history_response(self) -> None:
        short = response(
            [
                {"date": "2024-01-03", "value": 1000},
                {"date": "2024-01-04", "value": 1010},
            ]
        )
        long = response(
            [
                {"date": "2024-01-02", "value": 995},
                {"date": "2024-01-03", "value": 1000},
                {"date": "2024-01-04", "value": 1010},
            ]
        )

        def entry(payload: dict[str, object]) -> dict[str, object]:
            encoded = base64.b64encode(json.dumps(payload).encode()).decode()
            return {
                "request": {
                    "method": "POST",
                    "url": "https://example.test/ftgw/digital/portfolio/api/BalanceHistory",
                },
                "response": {
                    "status": 200,
                    "content": {"encoding": "base64", "text": encoded},
                },
            }

        har = {"log": {"entries": [entry(short), entry(long)]}}
        source_type, count, index, rows, reordered = parser.extract(har)
        self.assertEqual((source_type, count, index, reordered), ("har", 2, 1, False))
        self.assertEqual(len(rows), 3)

    def test_duplicate_dates_fail_without_echoing_dates(self) -> None:
        payload = response(
            [
                {"date": "2024-01-02", "value": 1000},
                {"date": "2024-01-02", "value": 1010},
            ]
        )
        with self.assertRaises(parser.ParseError) as raised:
            parser.extract(payload)
        self.assertIn("duplicate observation dates", str(raised.exception))
        self.assertNotIn("2024-01-02", str(raised.exception))

    def test_invalid_values_are_not_echoed(self) -> None:
        payload = response(
            [
                {"date": "2024-01-02", "value": 1000},
                {"date": "2024-01-03", "value": "PRIVATE_VALUE"},
            ]
        )
        with self.assertRaises(parser.ParseError) as raised:
            parser.extract(payload)
        self.assertNotIn("PRIVATE_VALUE", str(raised.exception))

    def test_cli_diagnostics_do_not_include_balance_values(self) -> None:
        payload = response(
            [
                {"date": "2024-01-02", "value": 123456.78},
                {"date": "2024-01-03", "value": 123400.00},
            ]
        )
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "response.json"
            output_path = Path(directory) / "values.csv"
            input_path.write_text(json.dumps(payload), encoding="utf-8")
            stdout = io.StringIO()
            old_stdout = parser.sys.stdout
            try:
                parser.sys.stdout = stdout
                result = parser.main([str(input_path), "--output", str(output_path)])
            finally:
                parser.sys.stdout = old_stdout
        self.assertEqual(result, 0)
        self.assertNotIn("123456", stdout.getvalue())
        self.assertNotIn("123400", stdout.getvalue())

    @patch("parse_balance_history.subprocess.run")
    def test_clipboard_input_is_cleared_after_read(self, run_mock) -> None:
        payload = response(
            [
                {"date": "2024-01-02", "value": 1000},
                {"date": "2024-01-03", "value": 1010},
            ]
        )
        run_mock.side_effect = [
            parser.subprocess.CompletedProcess(["pbpaste"], 0, stdout=json.dumps(payload)),
            parser.subprocess.CompletedProcess(["pbcopy"], 0),
        ]

        loaded, cleared = parser.load_payload(None, clipboard=True)

        self.assertEqual(loaded, payload)
        self.assertTrue(cleared)
        self.assertEqual(
            run_mock.call_args_list,
            [
                call(["pbpaste"], check=True, capture_output=True, text=True),
                call(["pbcopy"], check=True, input="", text=True),
            ],
        )

    def test_input_file_and_clipboard_are_mutually_exclusive(self) -> None:
        with self.assertRaisesRegex(parser.ParseError, "exactly one"):
            parser.load_payload(Path("response.json"), clipboard=True)


if __name__ == "__main__":
    unittest.main()
