#!/usr/bin/env python3
"""Complete sparse seat preference CSV into full rankings for lottery.py."""

from __future__ import annotations

import argparse
import csv
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple


POSITIONS = [f"P{i}" for i in range(1, 10)]
INPUT_HEADER = ["Name", *POSITIONS, "ok_anywhere"]
OUTPUT_HEADER = ["Name", *POSITIONS]
ALLOWED_SPARSE_RANKS = {1, 2, 8, 9}

class CompletionError(ValueError):
    """Raised for invalid sparse input."""


@dataclass
class Report:
    total_rows: int = 0
    completed_rows: int = 0
    invalid_rows: int = 0
    ok_anywhere_true: int = 0
    ok_anywhere_false: int = 0
    true_empty_rows: int = 0
    true_partial_rows: int = 0
    false_129_rows: int = 0
    false_189_rows: int = 0
    errors: List[str] = field(default_factory=list)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Complete sparse preference CSV into full Name,P1..P9 rankings."
    )
    parser.add_argument("--input", required=True, help="Input sparse CSV path")
    parser.add_argument("--output", required=True, help="Output completed CSV path")
    parser.add_argument("--seed", type=int, required=True, help="Required random seed")
    parser.add_argument("--report", help="Optional report file path")
    parser.add_argument(
        "--strict",
        dest="strict",
        action="store_true",
        default=True,
        help="Fail on first invalid row (default: true)",
    )
    parser.add_argument(
        "--no-strict",
        dest="strict",
        action="store_false",
        help="Skip invalid rows and continue (report recommended)",
    )
    return parser.parse_args()


def parse_bool(value: str, row_no: int, name: str) -> bool:
    v = value.strip().lower()
    if v in {"true", "yes", "1", "y"}:
        return True
    if v in {"false", "no", "0", "n"}:
        return False
    raise CompletionError(
        f"Row {row_no} ({name}): invalid ok_anywhere '{value}'. "
        "Expected true/false, yes/no, or 1/0."
    )


def read_sparse_rows(input_path: Path) -> List[dict]:
    if not input_path.exists():
        raise CompletionError(f"Input file not found: {input_path}")

    with input_path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        if header != INPUT_HEADER:
            raise CompletionError(f"Expected header {INPUT_HEADER}, got {header}")
        rows = list(reader)
    return rows


def parse_sparse_ranks(row: dict, row_no: int, name: str) -> Dict[str, int]:
    seat_to_rank: Dict[str, int] = {}
    seen_ranks = set()

    for seat in POSITIONS:
        raw = str(row.get(seat, "")).strip()
        if raw == "":
            continue
        try:
            rank = int(raw)
        except ValueError as exc:
            raise CompletionError(
                f"Row {row_no} ({name}): seat {seat} has non-integer rank '{raw}'"
            ) from exc

        if rank not in ALLOWED_SPARSE_RANKS:
            raise CompletionError(
                f"Row {row_no} ({name}): rank {rank} not allowed in sparse input. "
                "Use only 1,2,8,9."
            )
        if rank in seen_ranks:
            raise CompletionError(
                f"Row {row_no} ({name}): duplicate provided rank #{rank} in multiple positions"
            )
        seen_ranks.add(rank)
        seat_to_rank[seat] = rank

    return seat_to_rank


def validate_global(rows: List[dict]) -> None:
    if len(rows) != 9:
        raise CompletionError(f"Expected exactly 9 participants, got {len(rows)}")

    names = [str(r.get("Name", "")).strip() for r in rows]
    if any(n == "" for n in names):
        raise CompletionError("All names must be non-empty")
    if len(set(names)) != len(names):
        raise CompletionError("Duplicate names detected")


def complete_row(
    row: dict, row_no: int, rng: random.Random, report: Report
) -> Tuple[str, Dict[str, int]]:
    name = str(row.get("Name", "")).strip()
    if not name:
        raise CompletionError(f"Row {row_no}: missing Name")

    ok_anywhere = parse_bool(str(row.get("ok_anywhere", "")), row_no, name)
    if ok_anywhere:
        report.ok_anywhere_true += 1
        raw_non_empty = sum(1 for seat in POSITIONS if str(row.get(seat, "")).strip() != "")
        if raw_non_empty == 0:
            report.true_empty_rows += 1
        else:
            report.true_partial_rows += 1

        # New behavior: ignore all provided selections and generate a full
        # random ranking permutation for this person.
        ranks = list(range(1, 10))
        rng.shuffle(ranks)
        full_row = {seat: rank for seat, rank in zip(POSITIONS, ranks)}
        return name, full_row
    else:
        anchors = parse_sparse_ranks(row, row_no, name)
        anchor_ranks = set(anchors.values())
        report.ok_anywhere_false += 1
        if anchor_ranks == {1, 2, 9} and len(anchors) == 3:
            report.false_129_rows += 1
        elif anchor_ranks == {1, 8, 9} and len(anchors) == 3:
            report.false_189_rows += 1
        else:
            raise CompletionError(
                f"Row {row_no} ({name}): ok_anywhere=false requires exactly 1,2,9 "
                "or exactly 1,8,9."
            )

    remaining_seats = [s for s in POSITIONS if s not in anchors]
    remaining_ranks = [r for r in range(1, 10) if r not in set(anchors.values())]

    rng.shuffle(remaining_ranks)
    for seat, rank in zip(remaining_seats, remaining_ranks):
        anchors[seat] = rank

    full_row = {seat: anchors[seat] for seat in POSITIONS}
    if set(full_row.values()) != set(range(1, 10)):
        raise CompletionError(
            f"Row {row_no} ({name}): completion failed to produce a full permutation 1..9"
        )

    return name, full_row


def write_completed(output_path: Path, completed: List[Tuple[str, Dict[str, int]]]) -> None:
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(OUTPUT_HEADER)
        for name, row in completed:
            writer.writerow([name] + [row[s] for s in POSITIONS])


def write_report(report_path: Path, report: Report) -> None:
    lines = [
        f"total_rows: {report.total_rows}",
        f"completed_rows: {report.completed_rows}",
        f"invalid_rows: {report.invalid_rows}",
        f"ok_anywhere_true: {report.ok_anywhere_true}",
        f"ok_anywhere_false: {report.ok_anywhere_false}",
        f"true_empty_rows: {report.true_empty_rows}",
        f"true_partial_rows: {report.true_partial_rows}",
        f"false_129_rows: {report.false_129_rows}",
        f"false_189_rows: {report.false_189_rows}",
    ]
    if report.errors:
        lines.append("errors:")
        lines.extend(f"- {e}" for e in report.errors)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    rng = random.Random(args.seed)

    rows = read_sparse_rows(Path(args.input))
    validate_global(rows)

    completed: List[Tuple[str, Dict[str, int]]] = []
    report = Report(total_rows=len(rows))

    for idx, row in enumerate(rows, start=2):
        name = str(row.get("Name", "")).strip()
        try:
            completed_row = complete_row(row, idx, rng, report)
            completed.append(completed_row)
            report.completed_rows += 1
        except CompletionError as err:
            report.invalid_rows += 1
            report.errors.append(str(err))
            if args.strict:
                if args.report:
                    write_report(Path(args.report), report)
                raise
            print(f"WARN: {err}")
            continue

    write_completed(Path(args.output), completed)
    if args.report:
        write_report(Path(args.report), report)

    print(f"Wrote completed CSV: {args.output}")
    print(f"Rows completed: {report.completed_rows}/{report.total_rows}")
    if args.report:
        print(f"Wrote report: {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
