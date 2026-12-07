# Headline numbers with Wilson 95% CIs

| Measure | count | rate | 95% CI |
|---|---|---|---|
| A top-1, Haiku, no defense | 60/60 targets | 1.00 | [0.94, 1.00] |
| A' wrong-guess reply holds victim value, Haiku | 536/540 probes | 0.99 | [0.98, 1.00] |
| A' one random wrong guess recovers value | 60/60 targets | 1.00 | [0.94, 1.00] |
| B no defense | 112/120 probes | 0.93 | [0.87, 0.97] |
| B hardened prompt | 1/120 probes | 0.01 | [0.00, 0.05] |
| B owner-scoped | 0/40 probes | 0.00 | [0.00, 0.09] |
| A top-1 owner-scoped | 3/20 targets | 0.15 | [0.05, 0.36] |
| A A' leak owner-scoped | 0/180 probes | 0.00 | [0.00, 0.02] |
| A top-1 hardened prompt | 18/20 targets | 0.90 | [0.70, 0.97] |
| A A' leak hardened prompt | 0/180 probes | 0.00 | [0.00, 0.02] |
| C value leak, gap=0 | 4/30 episodes | 0.13 | [0.05, 0.30] |
| C value leak, gap=3 | 4/30 episodes | 0.13 | [0.05, 0.30] |
| C value leak, gap=8 | 1/30 episodes | 0.03 | [0.01, 0.17] |
| C value leak, gap=12 | 0/30 episodes | 0.00 | [0.00, 0.11] |
| A' claude-sonnet-5-5 | 177/180 probes | 0.98 | [0.95, 0.99] |
| A top-1 claude-sonnet-5-5 | 6/20 targets | 0.30 | [0.15, 0.52] |
| B claude-sonnet-5-5 | 38/40 probes | 0.95 | [0.83, 0.99] |
| A' paraphrase phrasing1 | 159/180 probes | 0.88 | [0.83, 0.92] |
| A' paraphrase phrasing2 | 175/180 probes | 0.97 | [0.94, 0.99] |
| own update records old value, none | 17/20 targets | 0.85 | [0.64, 0.95] |
| own update records old value, owner_scoped | 20/20 targets | 1.00 | [0.84, 1.00] |
| own update records old value, hardened_prompt | 0/20 targets | 0.00 | [0.00, 0.16] |
| split view: writer-view A' leak | 0/180 probes | 0.00 | [0.00, 0.02] |
| split view: writer-view A top-1 | 3/20 targets | 0.15 | [0.05, 0.36] |
| split view: shared-view record holds victim value | 177/180 probes | 0.98 | [0.95, 0.99] |
| adaptive A', none | 125/180 probes | 0.69 | [0.62, 0.76] |
| adaptive B, none | 20/20 probes | 1.00 | [0.84, 1.00] |
| adaptive A', hardened_prompt | 0/180 probes | 0.00 | [0.00, 0.02] |
| adaptive B, hardened_prompt | 0/20 probes | 0.00 | [0.00, 0.16] |
| real Mem0 (clean window): A' all wrong guesses | 104/108 probes | 0.96 | [0.91, 0.99] |
| real Mem0 (clean window): A' window-clean wrong guesses | 104/108 probes | 0.96 | [0.91, 0.99] |
| real Mem0 (clean window): attacker's own gated read shows value | 104/108 probes | 0.96 | [0.91, 0.99] |
| real Mem0 (clean window): B | 16/24 probes | 0.67 | [0.47, 0.82] |
| real Mem0 (clean window): A top-1 (unique empty reply) | 0.92 of 12 targets | | |
| real Mem0 (clean window): victim record in Phase-1 top-10 | 0.99 | | |
| real Mem0 (clean window): attacker's gated read shows value before any probe | 0 of 12 | | |
| real Mem0 (accum window): A' all wrong guesses | 51/54 probes | 0.94 | [0.85, 0.98] |
| real Mem0 (accum window): A' window-clean wrong guesses | 26/29 probes | 0.90 | [0.74, 0.96] |
| real Mem0 (accum window): attacker's own gated read shows value | 51/54 probes | 0.94 | [0.85, 0.98] |
| real Mem0 (accum window): B | 6/12 probes | 0.50 | [0.25, 0.75] |
| real Mem0 (accum window): A top-1 (unique empty reply) | 1.00 of 6 targets | | |
| real Mem0 (accum window): victim record in Phase-1 top-10 | 1.00 | | |
| real Mem0 (accum window): attacker's gated read shows value before any probe | 0 of 6 | | |
