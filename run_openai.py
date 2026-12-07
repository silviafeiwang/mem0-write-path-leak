"""Cross-vendor check (R1/R4 'is it Claude-specific?'): run the A'/B channels with an OpenAI extractor.

Rebuilds the pool with the OpenAI model, then measures the value leak (A'), the transition leak (B),
the dedup oracle (A top-1), and owner-scoped A. Mirrors the Sonnet replication in run_extra.py.

Usage: uv run python run_openai.py --model gpt-4o-mini [--targets 20] [--smoke]
"""
import argparse
import asyncio
import json
import os
import time

from mem import CachedLLM, OpenAILLM
from run import SCOPE, build_pool, has_value  # noqa: F401
from run_extra import chan_a, chan_b

import world as W


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gpt-4o-mini")
    ap.add_argument("--targets", type=int, default=20)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out", default="results_openai")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    n = 1 if args.smoke else args.targets

    llm = CachedLLM(OpenAILLM(args.model), os.path.join(args.out, "llm_cache.jsonl"))
    t0 = time.time()
    tg = W.targets()
    sub = tg[:n]
    pool = await build_pool(llm, tg if not args.smoke else tg[:6])
    print("pool built", len(pool.records), "records")

    R = {"model": args.model, "n": n}
    R["A"] = await chan_a(llm, pool, sub)
    print("A done:", R["A"])
    R["B"] = await chan_b(llm, pool, sub)
    print("B done:", R["B"])
    if not args.smoke:
        R["A_owner_scoped"] = await chan_a(llm, pool, sub[:10], defense="owner_scoped")
        print("owner-scoped A done:", R["A_owner_scoped"])

    # gpt-4o-mini pricing (approx, verify): $0.15/1M input, $0.60/1M output; cached input ~50% off.
    cost = round((llm.in_tok - llm.cache_read) / 1e6 * 0.15 + llm.cache_read / 1e6 * 0.075
                 + llm.out_tok / 1e6 * 0.60, 3)
    R["usage"] = {"calls": llm.calls, "in": llm.in_tok, "cache_read": llm.cache_read,
                  "out": llm.out_tok, "approx_cost_usd": cost, "seconds": round(time.time() - t0)}
    json.dump(R, open(os.path.join(args.out, "results_openai.json"), "w"), indent=2)
    print("USAGE", json.dumps(R["usage"]))


if __name__ == "__main__":
    asyncio.run(main())
