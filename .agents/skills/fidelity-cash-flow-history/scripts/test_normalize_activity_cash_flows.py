#!/usr/bin/env python3
"""Synthetic tests for normalize_activity_cash_flows.py."""

from __future__ import annotations

import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

import normalize_activity_cash_flows as parser

HEADERS = [
    "Run Date",
    "Action",
    "Symbol",
    "Description",
    "Type",
    "Price ($)",
    "Quantity",
    "Commission ($)",
    "Fees ($)",
    "Accrued Interest ($)",
    "Amount ($)",
    "Cash Balance ($)",
    "Settlement Date",
]


def activity_row(run_date: str, action: str, amount: str, symbol: str = "") -> list[str]:
    return [
        run_date,
        action,
        symbol,
        "Synthetic description",
        "Cash",
        "",
        "",
        "",
        "",
        "",
        amount,
        "",
        "",
    ]


def write_export(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Synthetic Fidelity export"])
        writer.writerow(HEADERS)
        writer.writerows(rows)


class NormalizeActivityCashFlowsTests(unittest.TestCase):
    def test_explicit_incoming_and_outgoing_cash_are_accepted(self) -> None:
        incoming = parser.ActivityRecord(
            0, 3, date(2024, 1, 2), "DIRECT DEPOSIT", "", parser.Decimal("1000"), ()
        )
        outgoing = parser.ActivityRecord(
            0,
            4,
            date(2024, 1, 3),
            "ELECTRONIC FUNDS TRANSFER PAID",
            "",
            parser.Decimal("-250"),
            (),
        )

        incoming_candidate = parser.classify(incoming)
        outgoing_candidate = parser.classify(outgoing)

        self.assertEqual(incoming_candidate.status, "explicit_external_flow")
        self.assertEqual(incoming_candidate.direction, "deposit")
        self.assertEqual(outgoing_candidate.status, "explicit_external_flow")
        self.assertEqual(outgoing_candidate.direction, "withdrawal")

    def test_output_inside_repository_is_rejected(self) -> None:
        with self.assertRaisesRegex(
            parser.ParseError,
            "cash_flow_output_must_be_outside_repository_or_under_private",
        ):
            parser.write_candidates(
                parser.ROOT / "unsafe-cash-flows.csv",
                [],
                overwrite=False,
            )

    def test_sign_mismatch_requires_review(self) -> None:
        record = parser.ActivityRecord(
            0,
            3,
            date(2024, 1, 2),
            "CHECK RECEIVED",
            "",
            parser.Decimal("-100"),
            (),
        )
        candidate = parser.classify(record)
        self.assertEqual(candidate.status, "needs_review")
        self.assertEqual(candidate.rule, "explicit_cash_phrase_sign_mismatch")

    def test_symbol_distribution_is_not_a_cash_flow_candidate(self) -> None:
        record = parser.ActivityRecord(
            0,
            3,
            date(2024, 1, 2),
            "DISTRIBUTION SYNTHETIC FUND",
            "SYN",
            parser.Decimal("25"),
            (),
        )
        self.assertIsNone(parser.classify(record))

    def test_zero_amount_activity_is_not_a_cash_flow_candidate(self) -> None:
        record = parser.ActivityRecord(
            0,
            3,
            date(2024, 1, 2),
            "ADJUSTMENT SYNTHETIC ADMINISTRATIVE ENTRY",
            "",
            parser.Decimal("0"),
            (),
        )
        self.assertIsNone(parser.classify(record))

    def test_transfer_and_delivery_require_review(self) -> None:
        transfer = parser.ActivityRecord(
            0,
            3,
            date(2024, 1, 2),
            "TRANSFERRED FROM ANOTHER ACCOUNT",
            "",
            parser.Decimal("500"),
            (),
        )
        delivery = parser.ActivityRecord(
            0,
            4,
            date(2024, 1, 3),
            "DELIVERED TO YOU SYNTHETIC SECURITY",
            "SYN",
            parser.Decimal("-100"),
            (),
        )
        self.assertEqual(parser.classify(transfer).status, "needs_review")
        self.assertEqual(parser.classify(delivery).status, "needs_review")

    def test_merge_deduplicates_overlapping_exports(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = root / "Fidelity_Activity_2024-01-01_to_2024-01-02.csv"
            second = root / "Fidelity_Activity_2024-01-02_to_2024-01-03.csv"
            duplicate = activity_row("01/02/2024", "DIRECT DEPOSIT", "100")
            write_export(first, [duplicate])
            write_export(second, [duplicate, activity_row("01/03/2024", "CHECK PAID", "-25")])

            records, raw_count, duplicate_count = parser.merge_records([first, second])

        self.assertEqual(raw_count, 3)
        self.assertEqual(len(records), 2)
        self.assertEqual(duplicate_count, 1)

    def test_output_is_private_and_redacts_account_tokens(self) -> None:
        candidate = parser.Candidate(
            run_date=date(2024, 1, 2),
            amount=parser.Decimal("100"),
            direction="unknown",
            status="needs_review",
            rule="transfer_requires_boundary_review",
            action_redacted=parser.redact_action("TRANSFERRED FROM X12-345678-9"),
            symbol_present=False,
            source_index=0,
            row_number=3,
        )
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "candidates.csv"
            parser.write_candidates(output, [candidate], overwrite=False)
            content = output.read_text(encoding="utf-8")
            mode = output.stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)
        self.assertIn("<ACCOUNT_REF>", content)
        self.assertNotIn("345678", content)

    def test_declared_windows_must_be_contiguous_for_expected_coverage(self) -> None:
        diagnostics = parser.window_diagnostics(
            [(date(2024, 1, 1), date(2024, 12, 30)), (date(2024, 12, 31), date(2025, 12, 30))],
            date(2024, 1, 1),
            date(2025, 12, 30),
        )
        self.assertEqual(diagnostics["declared_window_gaps"], 0)
        self.assertEqual(diagnostics["declared_window_overlaps"], 0)
        self.assertTrue(diagnostics["declared_windows_cover_expected_period"])

    def test_errors_do_not_echo_invalid_amounts(self) -> None:
        with self.assertRaises(parser.ParseError) as raised:
            parser.parse_amount("PRIVATE_VALUE")
        self.assertNotIn("PRIVATE_VALUE", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
