# Lab Seat Lottery — Hungarian-Only Project Plan

**Version:** 2.0  
**Date:** March 2026  
**Participants:** 9 lab members  
**Positions:** 9 designated desk positions

---

## 1. Problem Description

### Background

Our lab of 9 people is relocating to a new office with 9 desk positions. Each seat has different tradeoffs (light, noise, traffic, equipment proximity), so preferences are strong and often conflicting.

### Goal

Build a seat assignment system that is:

- Transparent and auditable
- Preference-aware
- Reproducible
- Easy to execute with one CSV input

### Method

Use the **Hungarian algorithm** to compute an assignment that minimizes total dissatisfaction across the group.

Primary cost function:

- `linear`: cost = rank

Optional comparison cost functions:

- `quadratic`: cost = rank^2
- `exponential`: cost = 2^rank

The first selected cost function is the **binding** result.

---

## 2. Input and Output

### Input

A 9x9 preference matrix collected via Google Sheet and exported as CSV:

```csv
Name,P1,P2,P3,P4,P5,P6,P7,P8,P9
Alice,3,1,5,2,4,6,7,8,9
Bob,1,4,2,5,3,7,6,9,8
Carol,5,3,1,4,2,8,9,6,7
...
```

Rules per participant row:

- Each rank must be an integer in `[1,9]`
- Every value `1..9` appears exactly once

### Output

`results.csv` containing assignment and received rank per selected Hungarian cost function.

Example columns:

| Person | Hungarian (Linear) Assignment | Hungarian (Linear) Rank Received | Hungarian (Quadratic) Assignment | Hungarian (Quadratic) Rank Received |
|--------|-------------------------------|----------------------------------|----------------------------------|-------------------------------------|
| Alice  | P4                            | 2                                | P2                               | 1                                   |
| Bob    | P1                            | 1                                | P1                               | 1                                   |

Also produced:

- Console summary
- `audit_log.txt`

---

## 3. Validation Rules

The script must reject invalid inputs with explicit errors.

Checks:

1. Exactly 9 data rows (participants)
2. Exact header: `Name,P1,P2,P3,P4,P5,P6,P7,P8,P9`
3. Unique, non-empty names
4. Each participant row is a permutation of `1..9`

---

## 4. Algorithm

### 4.1 Cost Matrix Construction

For participant `i` and seat `j`:

- `C[i][j] = rank(i, j)` for linear
- `C[i][j] = rank(i, j)^2` for quadratic
- `C[i][j] = 2^(rank(i, j))` for exponential

Lower is better.

### 4.2 Hungarian Optimization

Solve one-to-one assignment minimizing total cost:

```text
minimize   sum(C[i][assignment[i]])
subject to each participant gets one seat
           each seat assigned to one participant
```

Implementation:

- Preferred: `scipy.optimize.linear_sum_assignment`
- Fallback: exact brute-force search (n=9 is feasible)

### 4.3 Optional Random Tie-Break

Sometimes multiple assignments have identical minimum total cost.

To select among equal-cost optima reproducibly:

1. Shuffle participant order and seat order using a seed
2. Run Hungarian on shuffled matrix
3. Map result back to original names and seat IDs

This does **not** change optimality, only tie resolution.

---

## 5. Seed Protocol (Optional, tie-break mode only)

Tie-break seed can come from weather data:

```text
seed = round(temperature_c * humidity_pct)
```

Example:

```text
temperature = 18.5C
humidity = 62%
seed = round(18.5 * 62) = 1147
```

Protocol:

1. Agree weather source and timestamp in advance
2. Record screenshot and values
3. Record derived seed in `audit_log.txt`

If tie-break mode is off, no seed is required.

---

## 6. Implementation Details

### 6.1 System Overview

```text
Google Sheet -> CSV -> lottery.py -> results.csv + audit_log.txt + console summary
```

### 6.2 Suggested File Structure

```text
lab-seat-lottery/
├── README.md
├── Lab_Seat_Lottery_Project_Plan.md
├── preferences.csv
├── dummy_data_gen.py
├── lottery.py
├── results.csv
├── audit_log.txt
└── requirements.txt
```

### 6.3 Dependencies

- Python 3.8+
- `scipy` (optional, recommended)

---

## 7. CLI Reference

Primary run:

```bash
python3 lottery.py --input preferences.csv
```

Multiple cost functions (first is binding):

```bash
python3 lottery.py --input preferences.csv --hungarian-cost linear --hungarian-cost quadratic
```

Enable random tie-break with direct seed:

```bash
python3 lottery.py --input preferences.csv --hungarian-random-tie-break --hungarian-seed 999
```

Enable random tie-break with weather-based seed:

```bash
python3 lottery.py \
  --input preferences.csv \
  --hungarian-random-tie-break \
  --temperature-c 18.5 \
  --humidity-pct 62
```

---

## 8. Operational Workflow

1. Collect and lock all 9 rankings
2. Export CSV and share checksum (optional)
3. If using tie-break seed, record source and seed
4. Run script in screen share
5. Publish `results.csv` and `audit_log.txt`
6. Open short objection window for technical issues only

---

## 9. Dispute Handling

1. **Technical dispute**: rerun script with same input/options. Output must match.
2. **Policy dispute**: resolve by pre-agreed lab policy (outside script).
3. **Voluntary swaps**: allowed only by mutual consent and transparent reporting.

---

## Appendix A: Interpretation

- Lower total rank sum means better group-wide outcome.
- Lower worst individual rank means less severe downside for any one person.
- If multiple cost functions are run, the first selected one is the official assignment.

## Appendix B: Sample Console Summary

```text
===============================================
        LAB SEAT ASSIGNMENT RESULTS
===============================================
Primary method: Hungarian (linear)

-- Hungarian Results (Linear, PRIMARY (BINDING)) --
Alice      -> P4 (choice #2)
Bob        -> P1 (choice #1)
...
Total rank sum: 16
Average rank: 1.78
Worst individual outcome: choice #4
```
