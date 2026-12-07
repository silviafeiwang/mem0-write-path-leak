"""Multi-model extractor panel via OpenRouter: settle 'Claude quirk' vs 'capability effect' for A'/B.

Runs the A' (value leak), B (transition), and A top-1 channels with a panel of non-Claude extractors
across vendors and capability tiers. If capable non-Claude models leak high -> capability/faithfulness
effect (not Claude-specific). If they stay low like gpt-4o-mini -> the severe leak is Claude-specific.

Needs OPENROUTER_API_KEY in the environment. OpenRouter is OpenAI-compatible.

Usage: uv run python run_panel.py [--targets 15] [--models key1,key2] [--smoke]
"""
import argparse
import asyncio
import json
import os
import time

import world as W
from mem import CachedLLM, OpenAILLM
from run import SCOPE, build_pool, has_value  # noqa: F401
from run_extra import chan_a, chan_b

OR_BASE = "https://openrouter.ai/api/v1"
# Model ids to VERIFY against https://openrouter.ai/models before the paid run (ids drift).
# Verified live on OpenRouter 2026-11-20 with pricing (in/out per 1M tok).
MODELS = {
    "deepseek": "deepseek/deepseek-chat",              # $0.26/$1.03  capable
    "qwen-72b": "qwen/qwen-2.5-72b-instruct",          # $0.36/$0.40  capable open
    "llama-70b": "meta-llama/llama-3.3-70b-instruct",  # $0.71/$0.71  capable open
    "gemini-flash": "google/gemini-3.8-flash",         # $0.75/$3.75  capable (Google)
    "gemini-pro": "google/gemini-2.5-pro",             # $1.25/$10    capable (pricey)
    "gpt-4o": "openai/gpt-4o",                          # $2.50/$10    same-vendor contrast to 4o-mini
}
CHEAP = "deepseek,qwen-72b,llama-70b,gemini-flash"


async def run_one(name, model_id, tg, sub, out, smoke):
    llm = CachedLLM(OpenAILLM(model_id, 6, base_url=OR_BASE, api_key_env="OPENROUTER_API_KEY"),
                    os.path.join(out, "llm_cache.jsonl"))
    try:
        pool = await build_pool(llm, tg if not smoke else tg[:6])
        A = await chan_a(llm, pool, sub)
        B = await chan_b(llm, pool, sub)
        # pool_records and skip_correct tell "actually safe" from "couldn't follow the JSON/dedup format":
        # a model that emits no valid extraction shows A_prime=0 AND skip_correct~0 AND a thin pool.
        r = {"ok": True, "pool_records": len(pool.records), "A_top1": round(A["top1"], 3),
             "A_skip_correct": round(A["skip_correct"], 3), "A_prime": round(A["wrong_reply_leak"], 3),
             "B": round(B["leak"], 3), "calls": llm.calls, "in": llm.in_tok, "out": llm.out_tok}
    except Exception as e:  # a bad model id or format failure should not kill the panel
        r = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}"}
    print(name, model_id, "->", json.dumps(r))
    return name, model_id, r


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", type=int, default=15)
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out", default="results_panel")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    n = 1 if args.smoke else args.targets
    tg = W.targets()
    sub = tg[:n]

    chosen = [(k, MODELS[k]) for k in args.models.split(",") if k in MODELS]
    t0 = time.time()
    results = {}
    for name, mid in chosen:                   # sequential per model: fresh pool, clean cost accounting
        _, _, r = await run_one(name, mid, tg, sub, args.out, args.smoke)
        results[name] = {"model": mid, **r}
    out = {"n": n, "claude_haiku_ref": {"A_prime": 0.99, "B": 0.93},
           "openai_4o_mini_ref": {"A_prime": 0.02, "B": 0.12}, "panel": results,
           "seconds": round(time.time() - t0)}
    json.dump(out, open(os.path.join(args.out, "results_panel.json"), "w"), indent=2)
    print("\n== PANEL (A' value-leak rate; Claude-Haiku ref 0.99, gpt-4o-mini ref 0.02) ==")
    for name, r in results.items():
        print(f"  {name:12s} A' {r.get('A_prime','ERR')}  B {r.get('B','-')}  A-top1 {r.get('A_top1','-')}"
              f"  skip_correct {r.get('A_skip_correct','-')}  pool {r.get('pool_records','-')}"
              + ("" if r.get("ok") else f"  [{r.get('error')}]"))


if __name__ == "__main__":
    asyncio.run(main())
