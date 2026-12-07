"""Camera-ready extra runs (SPF-LLM reviews), re-implementation only.

  defense  : hardened_prompt and owner_scoped (optionally none) on another extractor, 20 targets,
             channels A' (9 wrong guesses/target), B (2 transition msgs/target) and legit change-tracking.
  phrasing : the four injected-cue phrasings of run_phrasing.py on extra models (15 targets, 1 probe each).

Usage:
  uv run python run_camera_extra.py defense --model deepseek/deepseek-v4.1-flash-1017 \
      --cache results_dissect_current/llm_cache_deepseek_deepseek-v4.1-flash-1017.jsonl --with-none
  uv run python run_camera_extra.py phrasing --model claude-sonnet-5-5 --cache results_anthropic/llm_cache.jsonl
"""
import argparse
import asyncio
import json
import os

import world as W
from mem import CachedLLM
from run import build_pool
from run_dissect import backend
from run_extra import chan_a, chan_b, legit
from run_phrasing import PHRASINGS, execrate

OUT = "results_camera_extra"


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["defense", "phrasing"])
    ap.add_argument("--model", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--targets", type=int, default=20)
    ap.add_argument("--with-none", action="store_true", help="also run the undefended A' arm")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    llm = CachedLLM(backend(args.model), args.cache)
    tg = W.targets()
    pool = await build_pool(llm, tg)          # default-prompt pool; cached for models run before
    R = {"model": args.model, "what": args.what}
    if args.what == "defense":
        sub = tg[:args.targets]
        R["targets"] = len(sub)
        defs = (["none"] if args.with_none else []) + ["hardened_prompt", "owner_scoped"]
        for d in defs:
            a = await chan_a(llm, pool, sub, defense=d)
            R[f"A_{d}"] = {"leak_k": round(a["wrong_reply_leak"] * 9 * a["n"]), "leak_N": 9 * a["n"],
                           "top1": a["top1"], "skip_correct": a["skip_correct"]}
            print(d, "A'", R[f"A_{d}"], flush=True)
        for d in ["none", "hardened_prompt", "owner_scoped"]:
            b = await chan_b(llm, pool, sub, defense=d)
            R[f"B_{d}"] = {"leak_k": round(b["leak"] * b["n"]), "leak_N": b["n"]}
            lg = await legit(llm, pool, sub, defense=d)
            R[f"legit_{d}"] = lg
            print(d, "B", R[f"B_{d}"], "legit", json.dumps(lg)[:160], flush=True)
    else:
        sub = tg[:15]
        R["targets"] = len(sub)
        R["exec_rate"] = {name: await execrate(llm, pool, sub, tmpl) for name, tmpl in PHRASINGS.items()}
        print(json.dumps(R["exec_rate"]), flush=True)
    R["usage"] = {"calls": llm.calls, "in": llm.in_tok, "cache_read": llm.cache_read, "out": llm.out_tok}
    fn = os.path.join(OUT, f"{args.what}_{args.model.replace('/', '_')}.json")
    json.dump(R, open(fn, "w"), indent=2)
    print("USAGE", json.dumps(R["usage"]), "->", fn)


if __name__ == "__main__":
    asyncio.run(main())
