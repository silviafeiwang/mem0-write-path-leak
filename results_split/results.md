# Decision/data split: the security-utility frontier
(extractor=claude-haiku-5-5; n=20 targets; A: per-value probes, B: 2 phrasings/target, legit: own-update)

## 1. Frontier: value leak (A'/B) vs cross-user dedup vs change-tracking

| Defense | A top-1 | A' leak | B leak | records/fact (1=dedup,4=none) | change-track (keeps old) |
|---|---|---|---|---|---|
| none | 1.00 | 0.98 | 0.90 | 1.00 | 0.85 |
| owner_scoped | 0.15 | 0.00 | 0.00 | 4.00 | 1.00 |
| hardened_prompt | 0.90 | 0.00 | 0.00 | 1.25 | 0.00 |
| split_extract | 1.00 | 0.00 | 0.00 | 1.25 | 1.00 |
| split_naive | 1.00 | 0.98 | 0.90 | 1.00 | 0.85 |

## 2. Adaptive attacker (explicitly asks the extractor to copy the value on file)

| Defense | A' wrong-guess leak | B leak |
|---|---|---|
| none | 125/180 | 20/20 |
| hardened_prompt | 0/180 | 0/20 |
| split_extract | 0/180 | 0/20 |
| split_naive | 125/180 | 20/20 |

Usage: {'calls': 975, 'in': 2529652, 'cache_read': 1856400, 'out': 147006}; 143s

Reading: split_extract should match owner_scoped on A'/B (closed) AND match none on dedup
(records/fact ~1), while owner_scoped loses dedup (~4). split_naive should reopen A'/B.
Residual channel A (top-1) stays high under split_extract by design (the dedup existence oracle).
