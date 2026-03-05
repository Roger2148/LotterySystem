#!/usr/bin/env python3
"""Lab seat lottery runner (Hungarian-only).

Implements:
- Input validation for 9 participants and 9 positions
- Hungarian optimization as the assignment method
- Optional seeded random tie-break among equal-cost optima
- Console output + CSV + audit log export
"""

from __future__ import annotations

import argparse
import csv
import itertools
import math
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

try:
    from scipy.optimize import linear_sum_assignment  # type: ignore

    SCIPY_AVAILABLE = True
except Exception:
    SCIPY_AVAILABLE = False


POSITIONS = [f"P{i}" for i in range(1, 10)]
ALLOWED_COSTS = {"linear", "quadratic", "exponential"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run lab seat assignment with Hungarian")
    parser.add_argument("--input", default="preferences.csv", help="Path to input CSV")
    parser.add_argument("--output", default="results.csv", help="Path to output CSV")
    parser.add_argument("--audit-log", default="audit_log.txt", help="Path to audit log")

    parser.add_argument(
        "--hungarian-cost",
        action="append",
        choices=sorted(ALLOWED_COSTS),
        help=(
            "Cost function for Hungarian assignment. Can be repeated. "
            "The first cost is treated as primary (binding). Defaults to linear."
        ),
    )

    parser.add_argument(
        "--hungarian-random-tie-break",
        action="store_true",
        help=(
            "Randomize row/column ordering before Hungarian to break ties among "
            "equally optimal solutions. Preserves optimal total cost."
        ),
    )
    parser.add_argument(
        "--hungarian-seed",
        type=int,
        help=(
            "Seed for Hungarian tie-break randomization. "
            "If not provided, you may use --seed or weather-based seed inputs."
        ),
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="Alias for --hungarian-seed (kept for compatibility)",
    )
    parser.add_argument(
        "--temperature-c",
        type=float,
        help="Weather temperature (C), used only to derive tie-break seed",
    )
    parser.add_argument(
        "--humidity-pct",
        type=float,
        help="Weather humidity (%), used only to derive tie-break seed",
    )
    return parser.parse_args()


def calculate_seed(temperature_celsius: float, humidity_percent: float) -> Tuple[int, float]:
    raw = temperature_celsius * humidity_percent
    seed = round(raw)
    return seed, raw


def load_and_validate_preferences(input_csv: Path) -> Tuple[List[str], Dict[str, Dict[str, int]]]:
    if not input_csv.exists():
        raise ValueError(f"Input file not found: {input_csv}")

    expected_columns = ["Name"] + POSITIONS
    with input_csv.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        if fieldnames != expected_columns:
            raise ValueError(f"Expected columns {expected_columns}, got {fieldnames}")
        rows = list(reader)

    if len(rows) != 9:
        raise ValueError(f"Expected exactly 9 participants, got {len(rows)}")

    names = [str(r["Name"]).strip() for r in rows]
    if any(not n for n in names):
        raise ValueError("All participant names must be non-empty")

    if len(set(names)) != 9:
        raise ValueError("Duplicate names detected")

    preferences: Dict[str, Dict[str, int]] = {}
    expected_set = set(range(1, 10))

    for idx, row in enumerate(rows):
        name = str(row["Name"]).strip()
        try:
            ranks = [int(row[p]) for p in POSITIONS]
        except Exception as exc:
            raise ValueError(f"Row {idx + 2} ({name}): all ranks must be integers") from exc

        if set(ranks) != expected_set:
            raise ValueError(
                f"Row {idx + 2} ({name}): each rank 1-9 must appear exactly once"
            )

        preferences[name] = {pos: rank for pos, rank in zip(POSITIONS, ranks)}

    return names, preferences


def build_cost_matrix(
    names: Sequence[str],
    positions: Sequence[str],
    preferences: Dict[str, Dict[str, int]],
    cost_fn: str,
) -> List[List[int]]:
    if cost_fn not in ALLOWED_COSTS:
        raise ValueError(f"Unsupported cost function: {cost_fn}")

    def cost(rank: int) -> int:
        if cost_fn == "linear":
            return rank
        if cost_fn == "quadratic":
            return rank * rank
        return int(math.pow(2, rank))

    matrix = []
    for name in names:
        matrix.append([cost(preferences[name][pos]) for pos in positions])
    return matrix


def run_hungarian(
    names: Sequence[str],
    preferences: Dict[str, Dict[str, int]],
    cost_fn: str,
    tie_break_seed: int | None = None,
) -> Tuple[Dict[str, str], Sequence[str], Sequence[str]]:
    working_names = list(names)
    working_positions = list(POSITIONS)

    if tie_break_seed is not None:
        rng = random.Random(tie_break_seed)
        rng.shuffle(working_names)
        rng.shuffle(working_positions)

    cost_matrix = build_cost_matrix(working_names, working_positions, preferences, cost_fn)

    if SCIPY_AVAILABLE:
        row_ind, col_ind = linear_sum_assignment(cost_matrix)
        assignment = {
            working_names[i]: working_positions[j] for i, j in zip(row_ind, col_ind)
        }
        return assignment, working_names, working_positions

    best_perm: Tuple[int, ...] | None = None
    best_cost = float("inf")
    for perm in itertools.permutations(range(len(working_positions))):
        total = 0
        for i, j in enumerate(perm):
            total += cost_matrix[i][j]
            if total > best_cost:
                break
        if total < best_cost:
            best_cost = total
            best_perm = perm

    if best_perm is None:
        raise RuntimeError("Failed to compute assignment")

    assignment = {working_names[i]: working_positions[j] for i, j in enumerate(best_perm)}
    return assignment, working_names, working_positions


def rank_of_assignment(name: str, position: str, preferences: Dict[str, Dict[str, int]]) -> int:
    return preferences[name][position]


def summarize(
    assignments: Dict[str, str],
    names: Iterable[str],
    preferences: Dict[str, Dict[str, int]],
) -> Tuple[int, float, int]:
    ranks = [rank_of_assignment(name, assignments[name], preferences) for name in names]
    total = sum(ranks)
    avg = total / len(ranks)
    worst = max(ranks)
    return total, avg, worst


def write_results_csv(
    output_csv: Path,
    names: Sequence[str],
    preferences: Dict[str, Dict[str, int]],
    hungarian_assignments: Dict[str, Dict[str, str]],
) -> None:
    columns = ["Person"]
    for cost_name in hungarian_assignments:
        title = cost_name.capitalize()
        columns.extend(
            [
                f"Hungarian ({title}) Assignment",
                f"Hungarian ({title}) Rank Received",
            ]
        )

    with output_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)

        for name in names:
            row: List[object] = [name]
            for cost_name, assignment in hungarian_assignments.items():
                pos = assignment[name]
                row.extend([pos, rank_of_assignment(name, pos, preferences)])
            writer.writerow(row)


def write_audit_log(
    audit_log: Path,
    primary_cost: str,
    hungarian_costs: Sequence[str],
    hungarian_random_tie_break: bool,
    hungarian_seed: int | None,
    raw_seed_product: float | None,
    temperature_c: float | None,
    humidity_pct: float | None,
    row_orders: Dict[str, Sequence[str]],
    col_orders: Dict[str, Sequence[str]],
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    lines = [
        f"timestamp_utc: {now}",
        f"hungarian_primary_cost: {primary_cost}",
        f"hungarian_costs: {', '.join(hungarian_costs)}",
        f"hungarian_random_tie_break: {hungarian_random_tie_break}",
        f"hungarian_seed: {hungarian_seed if hungarian_seed is not None else 'N/A'}",
        f"temperature_c: {temperature_c if temperature_c is not None else 'N/A'}",
        f"humidity_pct: {humidity_pct if humidity_pct is not None else 'N/A'}",
        f"raw_seed_product: {raw_seed_product if raw_seed_product is not None else 'N/A'}",
        f"scipy_available: {SCIPY_AVAILABLE}",
        "note: Hungarian primary cost result is binding.",
    ]

    for cost in hungarian_costs:
        lines.append(f"hungarian_{cost}_row_order: {', '.join(row_orders[cost])}")
        lines.append(f"hungarian_{cost}_col_order: {', '.join(col_orders[cost])}")

    audit_log.write_text("\n".join(lines) + "\n", encoding="utf-8")


def print_summary(
    names: Sequence[str],
    preferences: Dict[str, Dict[str, int]],
    hungarian_assignments: Dict[str, Dict[str, str]],
    primary_cost: str,
) -> None:
    print("=" * 47)
    print("        LAB SEAT ASSIGNMENT RESULTS")
    print("=" * 47)
    print(f"Primary method: Hungarian ({primary_cost})")
    print()

    baseline_total: int | None = None
    for cost_name, assignment in hungarian_assignments.items():
        label = "PRIMARY (BINDING)" if cost_name == primary_cost else "COMPARISON"
        print(f"-- Hungarian Results ({cost_name.capitalize()}, {label}) --")
        for name in names:
            pos = assignment[name]
            rank = rank_of_assignment(name, pos, preferences)
            print(f"{name:10s} -> {pos:2s} (choice #{rank})")
        total, avg, worst = summarize(assignment, names, preferences)
        print(f"Total rank sum: {total}")
        print(f"Average rank: {avg:.2f}")
        print(f"Worst individual outcome: choice #{worst}")
        if baseline_total is None:
            baseline_total = total
        else:
            print(f"Delta vs {primary_cost.capitalize()}: {total - baseline_total}")
        print()


def resolve_tie_break_seed(args: argparse.Namespace) -> Tuple[int | None, float | None]:
    direct_seed = args.hungarian_seed
    if args.seed is not None:
        if direct_seed is not None:
            raise ValueError("Use only one of --hungarian-seed or --seed")
        direct_seed = args.seed

    has_weather = args.temperature_c is not None or args.humidity_pct is not None
    if has_weather:
        if args.temperature_c is None or args.humidity_pct is None:
            raise ValueError("Provide both --temperature-c and --humidity-pct")
        weather_seed, raw = calculate_seed(args.temperature_c, args.humidity_pct)
    else:
        weather_seed, raw = None, None

    if not args.hungarian_random_tie_break:
        if direct_seed is not None or weather_seed is not None:
            raise ValueError(
                "Seed/weather options require --hungarian-random-tie-break"
            )
        return None, raw

    if direct_seed is not None and weather_seed is not None:
        raise ValueError("Choose either direct seed or weather-derived seed, not both")

    if direct_seed is not None:
        return direct_seed, raw
    if weather_seed is not None:
        return weather_seed, raw

    raise ValueError(
        "--hungarian-random-tie-break requires one of: --hungarian-seed/--seed or weather inputs"
    )


def main() -> int:
    args = parse_args()

    input_csv = Path(args.input)
    output_csv = Path(args.output)
    audit_log = Path(args.audit_log)

    names, preferences = load_and_validate_preferences(input_csv)

    hungarian_costs = args.hungarian_cost or ["linear"]
    seen = set()
    ordered_costs: List[str] = []
    for cost in hungarian_costs:
        if cost not in seen:
            ordered_costs.append(cost)
            seen.add(cost)

    primary_cost = ordered_costs[0]

    tie_break_seed, raw_seed_product = resolve_tie_break_seed(args)

    assignments_by_cost: Dict[str, Dict[str, str]] = {}
    row_orders: Dict[str, Sequence[str]] = {}
    col_orders: Dict[str, Sequence[str]] = {}

    for i, cost_name in enumerate(ordered_costs):
        per_cost_seed = tie_break_seed + i if tie_break_seed is not None else None
        assignment, row_order, col_order = run_hungarian(
            names,
            preferences,
            cost_name,
            tie_break_seed=per_cost_seed,
        )
        assignments_by_cost[cost_name] = assignment
        row_orders[cost_name] = row_order
        col_orders[cost_name] = col_order

    print_summary(names, preferences, assignments_by_cost, primary_cost)

    write_results_csv(output_csv, names, preferences, assignments_by_cost)
    write_audit_log(
        audit_log,
        primary_cost=primary_cost,
        hungarian_costs=ordered_costs,
        hungarian_random_tie_break=args.hungarian_random_tie_break,
        hungarian_seed=tie_break_seed,
        raw_seed_product=raw_seed_product,
        temperature_c=args.temperature_c,
        humidity_pct=args.humidity_pct,
        row_orders=row_orders,
        col_orders=col_orders,
    )

    print(f"Wrote: {output_csv}")
    print(f"Wrote: {audit_log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
