# Lab Seat Lottery — Project Plan (v2)

## 1. Problem Description

### Background

Our lab has 9 members relocating to a new office with 9 designated desk positions (P1–P9). Positions vary in desirability (privacy, window, noise, door distance), so we want a process that is transparent, auditable, and easier than manual negotiation.

### Objective

Build a seat assignment process that:

- Gives a one-to-one assignment (9 people, 9 seats)
- Uses participant preference input
- Is reproducible with explicit seeds
- Produces shareable outputs (`results.csv`, `audit_log.txt`)

### End-to-End Flow

```text
Sparse preference collection
(Name,P1..P9,ok_anywhere)
            |
            v
   completing_csv.py
   (seeded completion)
            |
            v
 Completed full preferences CSV
      (Name,P1..P9)
            |
            v
        lottery.py
    (Hungarian method)
            |
            v
 results.csv + audit_log.txt
```

---

## 2. Input Contracts

### 2.1 Sparse Input (for completion step)

`completing_csv.py` expects this exact header:

```csv
Name,P1,P2,P3,P4,P5,P6,P7,P8,P9,ok_anywhere
```

Meaning:

- `P1..P9` are optional sparse anchors.
- `ok_anywhere` accepts: `true/false`, `yes/no`, `1/0`.

#### Rules implemented in code

1. Exactly 9 rows.
2. Names must be non-empty and unique.
3. If `ok_anywhere=false`:
   - Must provide exactly `1,2,9` or exactly `1,8,9` across `P1..P9`.
   - Other sparse patterns are invalid.
   - Sparse ranks are validated (allowed set effectively `{1,2,8,9}`).
4. If `ok_anywhere=true`:
   - Any provided `P1..P9` values are ignored.
   - A full seeded random ranking is generated for that person.

### 2.2 Completed Input (for assignment step)

`lottery.py` expects this exact header:

```csv
Name,P1,P2,P3,P4,P5,P6,P7,P8,P9
```

Rules:

- Exactly 9 rows.
- Each row is a full permutation of ranks `1..9`.
- Names must be non-empty and unique.

---

## 3. Completion Step (`completing_csv.py`)

### Purpose

Convert sparse collection data into a full `Name,P1..P9` ranking matrix required by `lottery.py`.

### CLI

Required:

- `--input <path>`
- `--output <path>`
- `--seed <int>`

Optional:

- `--report <path>`
- `--strict` (default) / `--no-strict`

### Behavior Summary

- `ok_anywhere=false` rows:
  - Keep provided anchors (`1,2,9` or `1,8,9`)
  - Fill remaining ranks using seeded random permutation
- `ok_anywhere=true` rows:
  - Ignore all provided anchors
  - Generate complete seeded random permutation `1..9`

### Output

- Completed CSV (`Name,P1..P9`)
- Optional report including row counts and validation error messages

---

## 4. Assignment Step (`lottery.py`)

### Method

Use Hungarian optimization to produce one-to-one assignment minimizing total cost.

### Supported cost functions

- `linear` (default and primary)
- `quadratic`
- `exponential`

If multiple costs are specified, the first one is primary/binding.

### Tie-break mode in assignment

If multiple optimal solutions exist:

1. Default mode: solver/internal ordering
2. Optional randomized tie-break:
   - `--hungarian-random-tie-break`
   - seed via `--hungarian-seed` (or `--seed` alias) or weather-derived seed (`--temperature-c`, `--humidity-pct`)

### Output files

- `results.csv`
- `audit_log.txt`

`audit_log.txt` includes primary cost, selected costs, tie-break mode/seed, weather seed inputs (if used), and row/column orders per cost run.

---

## 5. CLI Examples

### 5.1 Completion

```bash
python3 completing_csv.py \
  --input partial_preferences.csv \
  --output preferences_completed.csv \
  --seed 20260306 \
  --report completion_report.txt
```

### 5.2 Assignment

```bash
python3 lottery.py --input preferences_completed.csv
```

### 5.3 Assignment with multiple costs

```bash
python3 lottery.py \
  --input preferences_completed.csv \
  --hungarian-cost linear \
  --hungarian-cost quadratic
```

### 5.4 Assignment with randomized tie-break

```bash
python3 lottery.py \
  --input preferences_completed.csv \
  --hungarian-random-tie-break \
  --hungarian-seed 999
```

---

## 6. Project Structure (Current)

```text
LotterySystem/
├── completing_csv.py
├── lottery.py
├── dummy_data_gen.py
├── README.md
├── Lab_Seat_Lottery_Project_Plan.md
├── Lab_Seat_Lottery_Project_Plan_v2.md
├── preferences.csv
├── results.csv
└── audit_log.txt
```

---

## 7. Validation Checklist

- [ ] Sparse CSV uses header `Name,P1..P9,ok_anywhere`.
- [ ] Exactly 9 participants and unique names.
- [ ] For `ok_anywhere=false`, each row is exactly `1,2,9` or `1,8,9`.
- [ ] Completion run succeeded (`completing_csv.py`).
- [ ] Completed CSV uses header `Name,P1..P9`.
- [ ] Completed CSV rows are full rank permutations.
- [ ] Assignment run succeeded (`lottery.py`).
- [ ] `results.csv` and `audit_log.txt` were generated.

---

## 8. Notes on Outcomes

- The process is auditable and reproducible (with seeds).
- Hungarian optimization improves group-level fit but does not guarantee everyone gets a top seat.
- If preferences are highly overlapping, tradeoffs are unavoidable.

---

**Document version:** 2.2  
**Change from v2.1:** Updated to current implemented pipeline (`completing_csv.py` + `lottery.py`) and current `ok_anywhere` behavior.
