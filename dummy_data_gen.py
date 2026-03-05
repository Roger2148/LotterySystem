#!/usr/bin/env python3
"""Generate valid dummy preference CSV data for the lab seat lottery."""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path
from typing import Dict, List


POSITIONS = [f"P{i}" for i in range(1, 10)]
DEFAULT_NAMES = [
    "Alice",
    "Bob",
    "Carol",
    "Dave",
    "Eve",
    "Frank",
    "Grace",
    "Hiro",
    "Iris",
]

# Seat feature map for natural-bias simulation.
# Positive values are generally desirable except door/noise, which are penalized
# in the scoring function.
SEAT_FEATURES: Dict[str, Dict[str, float]] = {
    "P1": {"privacy": 0.2, "window": 0.0, "door": 1.0, "noise": 0.7, "social": 0.4},
    "P2": {"privacy": 0.7, "window": 1.0, "door": 0.2, "noise": 0.3, "social": 0.5},
    "P3": {"privacy": 1.0, "window": 0.2, "door": 0.1, "noise": 0.1, "social": 0.2},
    "P4": {"privacy": 0.4, "window": 0.0, "door": 0.3, "noise": 0.4, "social": 1.0},
    "P5": {"privacy": 0.4, "window": 0.0, "door": 0.3, "noise": 0.4, "social": 1.0},
    "P6": {"privacy": 0.4, "window": 0.0, "door": 0.4, "noise": 0.5, "social": 1.0},
    "P7": {"privacy": 0.6, "window": 0.1, "door": 0.4, "noise": 0.5, "social": 0.4},
    "P8": {"privacy": 0.3, "window": 0.0, "door": 0.4, "noise": 0.9, "social": 0.4},
    "P9": {"privacy": 0.8, "window": 0.9, "door": 0.1, "noise": 0.2, "social": 0.3},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate dummy preferences.csv matching lottery validation rules."
    )
    parser.add_argument(
        "--output",
        default="preferences_dummy.csv",
        help="Output CSV path (default: preferences_dummy.csv)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional RNG seed for reproducible dummy data",
    )
    parser.add_argument(
        "--shuffle-names",
        action="store_true",
        help="Shuffle participant name order in output",
    )
    parser.add_argument(
        "--preference-model",
        choices=["uniform", "natural-bias"],
        default="uniform",
        help=(
            "Preference generation model. "
            "'uniform' is fully random; 'natural-bias' favors seats with "
            "privacy/window and avoids door/noise with person-level variation."
        ),
    )
    parser.add_argument(
        "--bias-strength",
        type=float,
        default=1.0,
        help=(
            "Scales shared natural-bias effects in 'natural-bias' mode "
            "(default: 1.0)"
        ),
    )
    parser.add_argument(
        "--individual-noise",
        type=float,
        default=0.35,
        help=(
            "Randomness level per person/seat in 'natural-bias' mode "
            "(default: 0.35)"
        ),
    )
    parser.add_argument(
        "--mask-middle",
        action="store_true",
        help=(
            "Output sparse rows for completing_csv.py by masking middle ranks "
            "(3..7). Keeps only anchors needed for completion."
        ),
    )
    parser.add_argument(
        "--ok-anywhere-rate",
        type=float,
        default=0.0,
        help=(
            "When --mask-middle is used, probability that a participant is "
            "marked ok_anywhere=true (default: 0.0)."
        ),
    )
    parser.add_argument(
        "--anywhere-empty-rate",
        type=float,
        default=0.5,
        help=(
            "When --mask-middle and ok_anywhere=true, probability to leave "
            "all P1..P9 blank (default: 0.5). Otherwise keeps rank 1 and 9."
        ),
    )
    return parser.parse_args()


def generate_uniform_rows(rng: random.Random, names: List[str]) -> List[List[int]]:
    rows: List[List[int]] = []
    base = list(range(1, 10))
    for _ in names:
        ranks = base[:]
        rng.shuffle(ranks)
        rows.append(ranks)
    return rows


def participant_taste(rng: random.Random, bias_strength: float) -> Dict[str, float]:
    return {
        "privacy": bias_strength * rng.uniform(0.8, 1.4),
        "window": bias_strength * rng.uniform(0.6, 1.2),
        "door_penalty": bias_strength * rng.uniform(0.8, 1.4),
        "noise_penalty": bias_strength * rng.uniform(0.7, 1.3),
        "social": rng.uniform(-0.2, 0.6),
    }


def generate_biased_rows(
    rng: random.Random,
    names: List[str],
    bias_strength: float,
    individual_noise: float,
) -> List[List[int]]:
    rows: List[List[int]] = []
    for _ in names:
        taste = participant_taste(rng, bias_strength)
        seat_scores: List[tuple[str, float]] = []
        for seat in POSITIONS:
            feat = SEAT_FEATURES[seat]
            score = (
                taste["privacy"] * feat["privacy"]
                + taste["window"] * feat["window"]
                - taste["door_penalty"] * feat["door"]
                - taste["noise_penalty"] * feat["noise"]
                + taste["social"] * feat["social"]
                + rng.uniform(-individual_noise, individual_noise)
            )
            seat_scores.append((seat, score))

        # Highest score means most preferred.
        seat_scores.sort(key=lambda x: x[1], reverse=True)
        rank_by_seat = {seat: rank for rank, (seat, _) in enumerate(seat_scores, start=1)}
        rows.append([rank_by_seat[seat] for seat in POSITIONS])
    return rows


def generate_rows(
    rng: random.Random,
    names: List[str],
    model: str,
    bias_strength: float,
    individual_noise: float,
) -> List[List[int]]:
    if model == "uniform":
        return generate_uniform_rows(rng, names)
    return generate_biased_rows(
        rng=rng,
        names=names,
        bias_strength=bias_strength,
        individual_noise=individual_noise,
    )


def rank_to_seat_map(row_ranks: List[int]) -> Dict[int, str]:
    return {rank: seat for seat, rank in zip(POSITIONS, row_ranks)}


def mask_rows_for_completion(
    rng: random.Random,
    names: List[str],
    full_rows: List[List[int]],
    ok_anywhere_rate: float,
    anywhere_empty_rate: float,
) -> List[Dict[str, object]]:
    sparse_rows: List[Dict[str, object]] = []
    for name, ranks in zip(names, full_rows):
        rank_seat = rank_to_seat_map(ranks)
        ok_anywhere = rng.random() < ok_anywhere_rate

        sparse: Dict[str, object] = {"Name": name, **{p: "" for p in POSITIONS}}
        sparse["ok_anywhere"] = "true" if ok_anywhere else "false"

        if ok_anywhere:
            # Optionally leave all blanks for max flexibility.
            if rng.random() >= anywhere_empty_rate:
                sparse[rank_seat[1]] = 1
                sparse[rank_seat[9]] = 9
        else:
            sparse[rank_seat[1]] = 1
            sparse[rank_seat[9]] = 9
            extra_rank = 2 if rng.random() < 0.5 else 8
            sparse[rank_seat[extra_rank]] = extra_rank

        sparse_rows.append(sparse)
    return sparse_rows


def main() -> int:
    args = parse_args()
    if args.bias_strength < 0:
        raise ValueError("--bias-strength must be >= 0")
    if args.individual_noise < 0:
        raise ValueError("--individual-noise must be >= 0")
    if not 0.0 <= args.ok_anywhere_rate <= 1.0:
        raise ValueError("--ok-anywhere-rate must be in [0, 1]")
    if not 0.0 <= args.anywhere_empty_rate <= 1.0:
        raise ValueError("--anywhere-empty-rate must be in [0, 1]")

    rng = random.Random(args.seed)

    names = DEFAULT_NAMES[:]
    if args.shuffle_names:
        rng.shuffle(names)

    rows = generate_rows(
        rng=rng,
        names=names,
        model=args.preference_model,
        bias_strength=args.bias_strength,
        individual_noise=args.individual_noise,
    )
    output = Path(args.output)

    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if args.mask_middle:
            sparse_rows = mask_rows_for_completion(
                rng=rng,
                names=names,
                full_rows=rows,
                ok_anywhere_rate=args.ok_anywhere_rate,
                anywhere_empty_rate=args.anywhere_empty_rate,
            )
            writer.writerow(["Name", *POSITIONS, "ok_anywhere"])
            for row in sparse_rows:
                writer.writerow([row["Name"], *[row[p] for p in POSITIONS], row["ok_anywhere"]])
        else:
            writer.writerow(["Name", *POSITIONS])
            for name, ranks in zip(names, rows):
                writer.writerow([name, *ranks])

    print(f"Wrote {len(names)} participants to {output}")
    print(f"Preference model: {args.preference_model}")
    print(f"Mask middle: {args.mask_middle}")
    if args.mask_middle:
        print(f"ok_anywhere_rate: {args.ok_anywhere_rate}")
        print(f"anywhere_empty_rate: {args.anywhere_empty_rate}")
    if args.preference_model == "natural-bias":
        print(f"Bias strength: {args.bias_strength}")
        print(f"Individual noise: {args.individual_noise}")
    if args.seed is not None:
        print(f"Seed: {args.seed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
