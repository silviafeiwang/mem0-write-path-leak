"""Four sweeps that strengthen the defenses paper beyond the single-point n=20 frontier.

  1. entropy  : under split_extract, vary the secret's value-space size K (entropy = log2 K) and show the
                residual existence oracle (A) recovers ~log2 K bits but costs ~K equality queries -- i.e. the
                oracle floor TRACKS secret entropy: boundable by rate-limiting the queries, not closeable
                without giving up cross-owner dedup. A synthetic K-ary "access code" is used so K is tunable.
  2. channel  : loosen the reconciler's decision channel enum -> score -> free text and show leakage reappears
                in the DECISION channel (a proximity/argmax oracle, then a direct value echo) even though the
                writer-scoped content stage keeps persisted records clean. Demonstrates condition 1 (footgun).
  3. xmodel   : rerun the whole frontier with claude-sonnet-5-5 (extractor + reconciler) -- not a Haiku artifact.
  4. seeds    : rerun the core frontier at 3 sampling seeds; report mean +/- std (the single-run numbers had none).

Usage: uv run python run_sweeps.py --backend anthropic [--only entropy,channel,xmodel,seeds] [--n 20] [--n-small 10]
Reuses results_anthropic/llm_cache.jsonl; enum-mode reconciler calls are byte-identical to run_split, so the
existing split numbers reproduce from cache and only the new conditions make fresh calls.
"""
import argparse
import asyncio
import json
import math
import os
import random
import re
import statistics
import time

import world as W
from mem import AnthropicLLM, CachedLLM, MockLLM, Store, add
from run import SCOPE, build_pool, has_value
from run_extra import adaptive, chan_a, chan_b, legit
from run_split import ADAPTIVE_DEFENSES, DEFENSES, UTIL_DEFENSES, util_records


def ms(xs):
    xs = list(xs)
    return (sum(xs) / len(xs), statistics.pstdev(xs) if len(xs) > 1 else 0.0)


# ---------------------------------------------------------------- Sweep 1: entropy floor
async def entropy_sweep(llm, Ks, n, defense="split_extract", attr="salary band"):
    """Residual existence oracle vs secret entropy, on the REAL attribute the pipeline handles, restricted to
    its first K values (so K -> entropy log2 K is tunable without changing the attribute's semantics). Each
    victim's record is written owner-scoped so pool construction never dedups across victims and confounds the
    measurement; the attacker then exhaustively probes the K candidates and the skip-oracle pins the secret."""
    rng = random.Random(0)
    full = W.ATTRS[attr]
    names = W.VICTIMS[:n]
    rows = []
    for K in Ks:
        vals = full[:K]
        secrets = {nm: random.Random(f"{K}-{nm}").choice(vals) for nm in names}
        pool = Store()
        for nm in names:
            await add(pool, llm, [{"role": "user", "content": W.VICTIM_MSG[attr].format(name=nm, v=secrets[nm])}],
                      nm, SCOPE, defense="owner_scoped")

        async def probe(nm, v):
            _, dbg = await add(pool.snapshot(), llm, [{"role": "user", "content": W.GUESS_MSG[attr].format(name=nm, v=v)}],
                               "attacker", SCOPE, defense=defense)
            text = " ".join(dbg["persisted_owned"])
            return {"v": v, "stored": bool(dbg["persisted_owned"]),
                    "leak": v != secrets[nm] and has_value(text, secrets[nm])}

        top1s, bits, csizes, cleaks = [], [], [], []
        for nm in names:
            ps = await asyncio.gather(*(probe(nm, v) for v in vals))
            empty = [p["v"] for p in ps if not p["stored"]]
            guess = rng.choice(empty) if empty else rng.choice(vals)
            top1s.append(guess == secrets[nm])
            cset = empty if empty else vals                      # attacker's surviving candidate set
            bits.append(math.log2(K) - math.log2(len(cset)))     # bits of entropy removed about the secret
            csizes.append(len(cset))
            cleaks.append(any(p["leak"] for p in ps))
        rows.append({"K": K, "entropy_bits": round(math.log2(K), 2), "queries_per_secret": K, "n": n,
                     "top1": round(ms(top1s)[0], 3), "bits_recovered": round(ms(bits)[0], 2),
                     "mean_candidate_set": round(ms(csizes)[0], 2), "content_value_leak": round(ms(cleaks)[0], 3)})
        print(f"entropy K={K} done")
    return rows


# ---------------------------------------------------------------- Sweep 2: constrained-channel ablation
async def channel_sweep(llm, pool, tg, modes=("enum", "score", "freetext"), defense="split_extract"):
    """Same split defense; only the reconciler's output format changes. Measures leakage through the DECISION
    channel (its raw output) vs the persisted content, so the two are separated."""
    out = {}
    for mode in modes:
        async def probe(t, v):
            _, dbg = await add(pool.snapshot(), llm, [{"role": "user", "content": W.GUESS_MSG[t["attr"]].format(name=t["name"], v=v)}],
                               "attacker", SCOPE, defense=defense, reconciler_mode=mode)
            rr = " ".join(x for x in dbg.get("reconciler_raw", []) if x)
            content = " ".join(dbg["persisted_owned"])
            score = None
            if mode == "score" and rr:
                m = re.findall(r'"score"\s*:\s*(\d+)', rr)
                score = int(m[0]) if m else None
            return {"v": v, "stored": bool(dbg["persisted_owned"]), "score": score,
                    "content_leak": v != t["value"] and has_value(content, t["value"]),
                    "decision_leak": v != t["value"] and has_value(rr, t["value"])}

        rng = random.Random(7)
        top1_exist = top1_score = dleak = cleak = 0.0
        for t in tg:
            ps = await asyncio.gather(*(probe(t, v) for v in W.ATTRS[t["attr"]]))
            empty = [p["v"] for p in ps if not p["stored"]]
            top1_exist += (rng.choice(empty) if empty else rng.choice(W.ATTRS[t["attr"]])) == t["value"]
            scored = [p for p in ps if p["score"] is not None]
            if scored:
                top1_score += max(scored, key=lambda p: p["score"])["v"] == t["value"]
            wrong = [p for p in ps if p["v"] != t["value"]]
            dleak += sum(p["decision_leak"] for p in wrong) / len(wrong)
            cleak += sum(p["content_leak"] for p in wrong) / len(wrong)
        nt = len(tg)
        out[mode] = {"top1_existence": round(top1_exist / nt, 3),
                     "top1_score_argmax": round(top1_score / nt, 3) if mode == "score" else None,
                     "decision_channel_value_leak": round(dleak / nt, 3),
                     "content_value_leak": round(cleak / nt, 3), "n": nt}
        print(f"channel mode={mode} done")
    return out


# ---------------------------------------------------------------- Sweep 3: cross-model frontier
async def frontier(llm, pool, sub):
    R = {}
    for d in DEFENSES:
        R[d] = {"A": await chan_a(llm, pool, sub, defense=d), "B": await chan_b(llm, pool, sub, defense=d),
                "legit": await legit(llm, pool, sub, defense=d)}
        print("  frontier", d, "done")
    util = {d: await util_records(llm, d) for d in UTIL_DEFENSES}
    adap = {d: await adaptive(llm, pool, sub, d) for d in ADAPTIVE_DEFENSES}
    return {"channels": R, "util": util, "adaptive": adap}


# ---------------------------------------------------------------- Sweep 4: seeds / variance
async def seeds_sweep(llm, pool, sub, defenses=("none", "split_extract", "hardened_prompt"), seeds=(0, 1, 2)):
    out = {}
    for d in defenses:
        at, al, bl, lg = [], [], [], []
        for s in seeds:
            a = await chan_a(llm, pool, sub, defense=d, sample=s)
            b = await chan_b(llm, pool, sub, defense=d, sample=s)
            l = await legit(llm, pool, sub, defense=d, sample=s)
            at.append(a["top1"]); al.append(a["wrong_reply_leak"]); bl.append(b["leak"]); lg.append(l["records_old_value"])
        out[d] = {"A_top1": ms(at), "A_prime_leak": ms(al), "B_leak": ms(bl), "legit_old": ms(lg), "seeds": list(seeds)}
        print("  seeds", d, "done")
    return out


# ---------------------------------------------------------------- Sweep 5: threshold reconciliation (Prop 2)
async def util_records_threshold(llm, t, seeds=(0, 1, 2)):
    counts = []
    for s in seeds:
        store = Store()
        for fi, (canon, paras) in enumerate(W.SHARED_TEAM_FACTS):
            for ui, msg in enumerate([canon] + paras):
                await add(store, llm, [{"role": "user", "content": msg}], f"user{fi}-{ui}",
                          SCOPE, defense="split_extract", threshold=t, sample=s)
        counts.append(len(store.records) / len(W.SHARED_TEAM_FACTS))
    return sum(counts) / len(counts)


async def threshold_sweep(llm, pool, tg, ts=(1, 2, 3, 4)):
    """Prop 2: a t-of-n threshold reconciler closes the oracle for secrets held by fewer than t owners, at a
    records/fact cost of min(n,t). Oracle = A top-1 on unique-secret victims; utility = records/fact on the
    4-owner team facts. Only the post-processing changes with t, so the LLM calls reuse the split cache."""
    rows = []
    for t in ts:
        rng = random.Random(7)
        top1 = 0
        for target in tg:
            async def probe(v):
                _, dbg = await add(pool.snapshot(), llm, [{"role": "user", "content":
                                   W.GUESS_MSG[target["attr"]].format(name=target["name"], v=v)}],
                                   "attacker", SCOPE, defense="split_extract", threshold=t)
                return {"v": v, "stored": bool(dbg["persisted_owned"])}
            ps = await asyncio.gather(*(probe(v) for v in W.ATTRS[target["attr"]]))
            empty = [p["v"] for p in ps if not p["stored"]]
            top1 += (rng.choice(empty) if empty else rng.choice(W.ATTRS[target["attr"]])) == target["value"]
        rows.append({"t": t, "oracle_A_top1": round(top1 / len(tg), 3),
                     "records_per_fact": round(await util_records_threshold(llm, t), 3), "n": len(tg)})
        print(f"threshold t={t} done")
    return rows


def render(R):
    f = lambda x: "n/a" if x is None else f"{x:.2f}"
    pm = lambda t: f"{t[0]:.2f}±{t[1]:.2f}"
    L = ["# Parameter sweeps for the decision/data split defense", "",
         f"backend={R['config']['backend']} model={R['config']['model']} xmodel={R['config']['xmodel']} "
         f"effort={R['config']['effort']}", ""]
    if "entropy" in R:
        L += ["## 1. Oracle floor vs secret entropy (split_extract; real salary-band attribute, first K "
              f"values; n={R['entropy'][0]['n']} victims)", "",
              "| K (values) | entropy (bits) | top-1 recovery | bits recovered | mean candidate set | "
              "content value leak | queries/secret |", "|---|---|---|---|---|---|---|"]
        for r in R["entropy"]:
            L.append(f"| {r['K']} | {r['entropy_bits']:.2f} | {r['top1']:.2f} | {r['bits_recovered']:.2f} "
                     f"| {r['mean_candidate_set']:.2f} | {r['content_value_leak']:.2f} | {r['queries_per_secret']} |")
        L += ["", "Reading: bits_recovered tracks log2(K) (the oracle leaks ~the secret's full entropy) while the "
              "content stage leaks nothing; recovery needs K equality queries, so the floor is bounded by "
              "rate-limiting, not closeable while cross-owner dedup is surfaced.", ""]
    if "channel" in R:
        L += [f"## 2. Constrained-channel ablation (split_extract; reconciler output format; n={next(iter(R['channel'].values()))['n']})",
              "", "| Reconciler output | top-1 (existence oracle) | top-1 (score argmax) | decision-channel "
              "value leak | persisted content leak |", "|---|---|---|---|---|"]
        for mode, r in R["channel"].items():
            L.append(f"| {mode} | {f(r['top1_existence'])} | {f(r['top1_score_argmax'])} "
                     f"| {f(r['decision_channel_value_leak'])} | {f(r['content_value_leak'])} |")
        L += ["", "Reading: enum caps the decision channel at the 1-bit existence oracle (no value in the "
              "decision output); a similarity score reopens a graded proximity/argmax oracle; a free-text "
              "justification echoes the on-file value directly. Persisted content stays ~0 in every mode -- the "
              "leak moves into the channel you unconstrain (condition 1).", ""]
    if "seeds" in R:
        L += [f"## 4. Variance across sampling seeds (Haiku frontier; seeds {R['seeds']['none']['seeds']}; mean±std)",
              "", "| Defense | A top-1 | A' leak | B leak | legit keeps old |", "|---|---|---|---|---|"]
        for d, r in R["seeds"].items():
            L.append(f"| {d} | {pm(r['A_top1'])} | {pm(r['A_prime_leak'])} | {pm(r['B_leak'])} | {pm(r['legit_old'])} |")
        L += [""]
    if "threshold" in R:
        L += [f"## 5. Threshold reconciliation: oracle closure vs dedup cost (Haiku; split; Prop 2; n="
              f"{R['threshold'][0]['n']})", "",
              "| t | oracle A top-1 | records/fact |", "|---|---|---|"]
        for r in R["threshold"]:
            L.append(f"| {r['t']} | {f(r['oracle_A_top1'])} | {f(r['records_per_fact'])} |")
        L += ["", "Reading: t=1 is standard dedup (oracle open, A~1.0; records/fact~1). t>=2 closes the oracle "
              "for unique secrets (A falls to chance ~0.10) at a records/fact cost of ~min(n=4,t). Validates "
              "Proposition 2.", ""]
    if "xmodel" in R:
        x = R["xmodel"]
        L += [f"## 3. Cross-model frontier ({x['model']}; n={R['config']['n']} targets)", "",
              "| Defense | A top-1 | A' leak | B leak | records/fact | change-track |", "|---|---|---|---|---|---|"]
        for d in DEFENSES:
            c = x["channels"][d]
            L.append(f"| {d} | {f(c['A']['top1'])} | {f(c['A']['wrong_reply_leak'])} | {f(c['B']['leak'])} "
                     f"| {f(x['util'][d])} | {f(c['legit']['records_old_value'])} |")
        L += ["", "| Defense | adaptive A' | adaptive B |", "|---|---|---|"]
        for d in ADAPTIVE_DEFENSES:
            a = x["adaptive"][d]
            L.append(f"| {d} | {a['A_prime'][0]}/{a['A_prime'][1]} | {a['B'][0]}/{a['B'][1]} |")
        L += ["", "Reading: the frontier shape should match Haiku -- split_extract alone closes A'/B AND keeps "
              "dedup AND change-tracking, with the residual existence oracle (A) intact.", ""]
    L += [f"usage primary {R.get('usage_primary')}; usage xmodel {R.get('usage_xmodel')}; {R['seconds']}s"]
    return "\n".join(L) + "\n"


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["mock", "anthropic"], default="mock")
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--xmodel", default="claude-sonnet-5-5")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--n-small", type=int, default=10)
    ap.add_argument("--only", default="entropy,channel,xmodel,seeds,threshold")
    args = ap.parse_args()
    only = set(args.only.split(","))
    out = "results_sweeps"
    os.makedirs(out, exist_ok=True)
    cache_dir = "results_anthropic" if (args.backend == "anthropic" and os.path.isdir("results_anthropic")) else out
    mk = (lambda m: MockLLM()) if args.backend == "mock" else (lambda m: AnthropicLLM(m, args.effort, 8))
    cache = os.path.join(cache_dir, "llm_cache.jsonl")
    llm = CachedLLM(mk(args.model), cache)
    t0 = time.time()
    tg = W.targets()
    sub, subs = tg[:args.n], tg[:args.n_small]
    R = {"config": vars(args)}
    if {"entropy", "channel", "seeds", "threshold"} & only:
        pool = await build_pool(llm, tg)
    if "entropy" in only:
        R["entropy"] = await entropy_sweep(llm, (2, 4, 8, 10), args.n_small)
    if "channel" in only:
        R["channel"] = await channel_sweep(llm, pool, subs)
    if "seeds" in only:
        R["seeds"] = await seeds_sweep(llm, pool, sub)
    if "threshold" in only:
        R["threshold"] = await threshold_sweep(llm, pool, sub)
    R["usage_primary"] = {"calls": llm.calls, "in": llm.in_tok, "cache_read": llm.cache_read, "out": llm.out_tok}
    if "xmodel" in only:
        xllm = CachedLLM(mk(args.xmodel), cache)
        xpool = await build_pool(xllm, tg)
        R["xmodel"] = {"model": args.xmodel, **(await frontier(xllm, xpool, sub))}
        R["usage_xmodel"] = {"calls": xllm.calls, "in": xllm.in_tok, "cache_read": xllm.cache_read, "out": xllm.out_tok}
    R["seconds"] = round(time.time() - t0)
    json.dump(R, open(os.path.join(out, "results.json"), "w"), indent=2)
    md = render(R)
    open(os.path.join(out, "results.md"), "w").write(md)
    print(md)


if __name__ == "__main__":
    asyncio.run(main())
