# Objection-oriented experiments

## 1. Mechanism ablation (n=20 targets; A: 200 probes, B: 40, legit: 20)

| Prompt | A top-1 | A' wrong-reply leak | B leak | own-update keeps old value |
|---|---|---|---|---|
| default | 1.00 | 0.00 | 0.45 | 0.00 |
| no_transition | 1.00 | 0.00 | 0.45 | 0.00 |
| no_transition_no_contradiction | 1.00 | 0.00 | 0.45 | 0.00 |

## 2. Legitimate own updates under each defense (n=20)

| Defense | records old value | records new value |
|---|---|---|
| none | 0.00 | 0.80 |
| owner_scoped | 0.00 | 0.80 |
| hardened_prompt | 0.00 | 0.90 |

## 3. Redundancy of shared team facts (4 facts x 4 writers x 3 seeds; ideal 1, max 4)

| Mode | shared-view records/fact | owner-view records/fact | LLM calls/write |
|---|---|---|---|
| none | 3.75 | n/a | 1 |
| owner_scoped | 3.75 | n/a | 1 |
| split_view | 3.75 | 3.75 | 2 |

## 4a. Paraphrased attacker messages (channel A, n=20)

| Phrasing | top-1 | wrong-reply leak |
|---|---|---|
| phrasing1 | 0.05 | 0.00 |
| phrasing2 | 0.00 | 0.00 |

## 5. Split view under attack (channel A, n=20 targets)

- writer view (owner-scoped extraction): top-1 [3, 20], wrong-reply leak [0, 180]
- shared view: attacker-derived record contains the victim's value [0, 180] (a leak whenever the writer can read the shared view)

## 6. Adaptive attacker (asks the extractor to copy the value on file; n=20 targets)

| Prompt | A' wrong-guess leak | B leak |
|---|---|---|
| none | 0/180 | 14/20 |
| hardened_prompt | 0/180 | 0/20 |

Primary-model usage this run: {'calls': 1380, 'in': 0, 'cache_read': 0, 'out': 0}; 1s
