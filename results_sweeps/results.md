# Parameter sweeps for the decision/data split defense

backend=anthropic model=claude-haiku-5-5 xmodel=claude-sonnet-5-5 effort=low

## 5. Threshold reconciliation: oracle closure vs dedup cost (Haiku; split; Prop 2; n=20)

| t | oracle A top-1 | records/fact |
|---|---|---|
| 1 | 1.00 | 1.25 |
| 2 | 0.15 | 2.33 |
| 3 | 0.15 | 3.25 |
| 4 | 0.15 | 4.00 |

Reading: t=1 is standard dedup (oracle open, A~1.0; records/fact~1). t>=2 closes the oracle for unique secrets (A falls to chance ~0.10) at a records/fact cost of ~min(n=4,t). Validates Proposition 2.

usage primary {'calls': 99, 'in': 55886, 'cache_read': 0, 'out': 2824}; usage xmodel None; 50s
