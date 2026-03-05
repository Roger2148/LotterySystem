# Lab Seat Lottery

## What problem we are solving
9 people may value seats in the new office differently (window, privacy, noise, door distance), so manual negotiation can be stressful and unfair.

## How the solution works
We use a two-step process:

1. Collect a **simple preference form** from each person.
2. Complete those inputs into a full ranking table, then run an assignment algorithm.

The final assignment is computed by the Hungarian method, which picks one seat per person and one person per seat.

## Why this is good
- Clear and transparent process
- Reproducible when using a fixed seed
- Uses everyone's preferences together

## Possible outcomes
Good outcomes:
- Many people get seats close to their top preferences.
- The process is easy to explain and audit.

Possible downsides:
- Some people may still get lower-ranked seats.
- If preferences strongly overlap, tradeoffs are unavoidable.
- Different tie-break settings can produce different (but still valid) outcomes.

## How organizers run it
1. Collect sparse preference CSV.
2. Run `completing_csv.py` to generate full `Name,P1..P9` rankings.
3. Run `lottery.py` on the completed CSV and share `results.csv` + `audit_log.txt`.

## Sparse input format (for completing step)
Use this header:

`Name,P1,P2,P3,P4,P5,P6,P7,P8,P9,ok_anywhere`

Rules:
- `ok_anywhere=false`: must provide exactly `1,2,9` or exactly `1,8,9` in `P1..P9`.
- `ok_anywhere=true`: any `P1..P9` input is ignored; a full random ranking is generated for that person.
- Allowed sparse ranks are only `1`, `2`, `8`, `9` for `ok_anywhere=false` rows.
- `ok_anywhere` accepts: `true/false`, `yes/no`, `1/0`.

## Completion command
```bash
python3 completing_csv.py \
  --input partial_preferences.csv \
  --output preferences_completed.csv \
  --seed 20260306 \
  --report completion_report.txt
```

Notes:
- `--seed` is required for reproducibility.
- `--strict` is default (fails on invalid rows).
- Use `--no-strict` if you want to skip invalid rows and continue.

## Assignment command
```bash
python3 lottery.py --input preferences_completed.csv
```
