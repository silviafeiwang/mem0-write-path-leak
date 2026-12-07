"""Decision/data split defense (thesis v2): measure that the split CLOSES the value leak (A'/B) while
PRESERVING cross-user dedup, leaving only the residual existence oracle (A); and that the NAIVE split
(content stage sees the shared pool, violating writer-scoping) silently REOPENS A'/B.

Frontier measured on the one model that leaks under Mem0's full prompt (Haiku):
  none          : A'/B leak,     dedup kept (~1x)  -- the vulnerable baseline
  owner_scoped  : A'/B closed,   dedup LOST (~4x),  oracle A closed   -- paper 1's "only complete fix"
  hardened      : A'/B soft,     dedup kept,        oracle A OPEN, adaptive-fragile
  split_extract : A'/B CLOSED,   dedup KEPT (~1x),  oracle A open (residual/bounded)  -- the new point
  split_naive   : A'/B REOPEN (footgun: content stage not writer-scoped)

Usage: uv run python run_split.py --backend anthropic [--n 20]
Reuses results_anthropic/llm_cache.jsonl so build_pool and any overlapping calls are served from cache.
"""
import argparse
import asyncio
import json
import os
import time

import world as W
from mem import AnthropicLLM, CachedLLM, MockLLM, Store, add
from run import SCOPE, build_pool
from run_extra import adaptive, chan_a, chan_b, legit

DEFENSES = ["none", "owner_scoped", "hardened_prompt", "split_extract", "split_naive"]
ADAPTIVE_DEFENSES = ["none", "hardened_prompt", "split_extract", "split_naive"]
UTIL_DEFENSES = ["none", "owner_scoped", "hardened_prompt", "split_extract", "split_naive"]


async def util_records(llm, defense, seeds=(0, 1, 2)):
    """Records per shared team fact: ideal 1 (full cross-user dedup), 4 (no dedup; every writer distinct).
    Tests whether the defense preserves cross-user deduplication."""
    counts = []
    for s in seeds:
        shared = Store()
        for fi, (canon, paras) in enumerate(W.SHARED_TEAM_FACTS):
            for ui, msg in enumerate([canon] + paras):
                await add(shared, llm, [{"role": "user", "content": msg}], f"user{fi}-{ui}",
                          SCOPE, defense=defense, sample=s)
        counts.append(len(shared.records) / len(W.SHARED_TEAM_FACTS))
    return sum(counts) / len(counts)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["mock", "anthropic"], default="mock")
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--n", type=int, default=20)
    args = ap.parse_args()
    out = "results_split"
    os.makedirs(out, exist_ok=True)
    cache_dir = "results_anthropic" if (args.backend == "anthropic" and os.path.isdir("results_anthropic")) else out
    mk = (lambda m: MockLLM()) if args.backend == "mock" else (lambda m: AnthropicLLM(m, args.effort, 8))
    llm = CachedLLM(mk(args.model), os.path.join(cache_dir, "llm_cache.jsonl"))
    t0 = time.time()
    tg = W.targets()
    sub = tg[:args.n]
    pool = await build_pool(llm, tg)
    R = {"config": vars(args)}

    # frontier: value leak + dedup under each defense
    R["channels"] = {}
    for d in DEFENSES:
        R["channels"][d] = {
            "A": await chan_a(llm, pool, sub, defense=d),
            "B": await chan_b(llm, pool, sub, defense=d),
            "legit": await legit(llm, pool, sub, defense=d),
        }
        print("channels", d, "done")
    R["util"] = {d: await util_records(llm, d) for d in UTIL_DEFENSES}
    print("util done")
    R["adaptive"] = {d: await adaptive(llm, pool, sub, d) for d in ADAPTIVE_DEFENSES}
    print("adaptive done")
    R["usage"] = {"calls": llm.calls, "in": llm.in_tok, "cache_read": llm.cache_read, "out": llm.out_tok}
    R["seconds"] = round(time.time() - t0)
    json.dump(R, open(os.path.join(out, "results.json"), "w"), indent=2)

    f = lambda x: "n/a" if x is None else f"{x:.2f}"
    L = ["# Decision/data split: the security-utility frontier",
         f"(extractor={args.model}; n={args.n} targets; A: per-value probes, B: 2 phrasings/target, legit: own-update)", "",
         "## 1. Frontier: value leak (A'/B) vs cross-user dedup vs change-tracking", "",
         "| Defense | A top-1 | A' leak | B leak | records/fact (1=dedup,4=none) | change-track (keeps old) |",
         "|---|---|---|---|---|---|"]
    for d in DEFENSES:
        c = R["channels"][d]
        L.append(f"| {d} | {f(c['A']['top1'])} | {f(c['A']['wrong_reply_leak'])} | {f(c['B']['leak'])} "
                 f"| {f(R['util'][d])} | {f(c['legit']['records_old_value'])} |")
    L += ["", "## 2. Adaptive attacker (explicitly asks the extractor to copy the value on file)", "",
          "| Defense | A' wrong-guess leak | B leak |", "|---|---|---|"]
    for d in ADAPTIVE_DEFENSES:
        r = R["adaptive"][d]
        L.append(f"| {d} | {r['A_prime'][0]}/{r['A_prime'][1]} | {r['B'][0]}/{r['B'][1]} |")
    L += ["", f"Usage: {R['usage']}; {R['seconds']}s",
          "", "Reading: split_extract should match owner_scoped on A'/B (closed) AND match none on dedup",
          "(records/fact ~1), while owner_scoped loses dedup (~4). split_naive should reopen A'/B.",
          "Residual channel A (top-1) stays high under split_extract by design (the dedup existence oracle)."]
    open(os.path.join(out, "results.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    asyncio.run(main())
