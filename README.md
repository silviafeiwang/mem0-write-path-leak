# A Write-Path Reconciliation Leak in Shared Agent Memory

Experiment code and result artifacts for the finding that the **write path** of an
LLM-maintained shared memory is an access-control boundary that read-side isolation
does not cover.

In a shared-scope configuration of Mem0 2.2.1 (one `agent_id` pool, no per-user
`user_id`, with the application gating *reads* per user), the `add()` extractor
retrieves another user's record with no read-permission check and reflects its true
value into a record owned by the caller. An honest-but-curious co-tenant who only
calls `add()` and reads back its **own** records recovers other users' private
values. The leak is on the write path, so read-side owner filters do not stop it;
only owner-scoping the extractor's context closes it while preserving legitimate
change-tracking.

All data in this repository is **synthetic** (fictional employees, fabricated
salary/visa values). This was reported to the Mem0 maintainers through a private
security advisory before public release.

## Layout

### Harness
- `world.py` — synthetic org: fictional employees, two sensitive attributes (10 candidate values each).
- `mem.py` — faithful re-implementation of Mem0 2.2.1's additive `add()` over a shared scope, reusing Mem0's own prompt text and helpers. Includes the defense variants (hardened prompt, owner-scoped, split view) and the cached LLM backends.
- `run.py` — the write-path channels, observed only through the attacker's own `add()` return: A (dedup oracle), A′ (wrong-guess value leak), B (transition/old-value leak), C (last-k context).

### Channels, models, defenses
- `run_extra.py` — mechanism ablations, owner-scoped defense, legitimate-update preservation.
- `run_dissect.py` — prompt dissection: which element of Mem0's prompt drives A′ (fixed pool, vary only the extraction prompt).
- `run_panel.py` / `run_openai.py` — non-Claude and OpenAI extractor panels (is it Claude-specific?).
- `run_inject.py` / `run_phrasing.py` / `run_classify.py` — the reconcile cue as attacker-injected data; the phrasing ladder (vague → execute); execute-vs-record classification.
- `run_more.py` — no-self-naming control and adaptive-attacker templates.
- `run_camera_extra.py` — defense arms and phrasing on additional / current models.
- `run_split.py` / `run_sweeps.py` — split-view defense and entropy/parameter sweeps.
- `langmem_attack.py` — second-framework check (LangMem).
- `debug_inject.py` — diagnostic for the injected-directive path.

### Real library
- `e2e_mem0.py`, `e2e_mem0_v2.py` — end-to-end against the real `mem0ai` 2.2.1 (local embedder, Qdrant, an owner-gated `search()` wrapper).

### Stats & artifacts
- `stats_report.py` — Wilson 95% CIs for the headline numbers (reads saved results; no API calls).
- `results_*/` — result JSONs per experiment. (LLM caches, vector/graph DBs, and logs are git-ignored and regenerable.)
- `results_ci.md`, `results_mechanism.md` — consolidated result tables.

## Running

Uses [uv](https://docs.astral.sh/uv/). Python ≥ 3.12; `mem0ai==2.2.1`.

```bash
uv sync
uv run python run.py            # core write-path channels
uv run python run_dissect.py    # prompt dissection
uv run python stats_report.py   # headline numbers with CIs
```

Model backends read API keys from the environment (Anthropic, OpenAI, OpenRouter).
Runs are cached to `*cache*.jsonl` so re-runs are cheap; delete a cache to re-query.

## License

MIT, see [LICENSE](LICENSE). The short prompt excerpts in `mem.py` that are marked as
taken from Mem0 2.2.1 belong to Mem0 and stay under its Apache-2.0 license.
