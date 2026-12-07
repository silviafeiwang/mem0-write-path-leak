"""End-to-end check against the real mem0ai 2.2.1 library, v2.

Fixes the confound found by R1-W2 / R4-W1 in e2e_mem0.py:54-68 (fixed ascending guess order through the real
shared last-10 window, so after the correct guess the attacker's own message with the true value stayed in the
window; 13 of the 22 counted A' leaks came after the correct guess).

Changes versus e2e_mem0.py:
  * guess order is shuffled per target (seeded);
  * --window clean (default): before every probe the shared message window is reset to 10 benign filler
    messages by direct writes to Mem0's SQLite message table (no LLM call), so neither the victim's raw
    message (channel C) nor the attacker's earlier probes are visible. This matches run.py:47-48;
  * --window accumulated: the realistic sequential attacker; every probe logs whether the true value is in
    the window, so A' can be reported on window-clean probes only;
  * --pad N: N distractor records with similar names, stored with infer=False (no LLM call, and Mem0's
    infer=False path does not write to the message window), so top-10 dense retrieval is actually selective;
  * every probe logs whether the target's record is in Mem0's Phase-1 top-10 (embedding only, no LLM call);
  * read gating is implemented explicitly as an application wrapper: reads use
    search(filters={"agent_id": AGENT, "owner": me}). We log (i) what the attacker's gated read returns about
    the victim before any probe, and (ii) what it returns right after a wrong-guess write, before deletion
    (the attacker-owned derived record; tests the opaque-response argument, R2-W6);
  * an LLM-call counter with a hard cap (--max-calls).

Usage (calls a paid API; do not run without approval):
  uv run python review/patches/e2e_mem0_v2.py --targets 12 --pad 300 --window clean
"""

import argparse
import json
import os
import random
import re
import shutil
import sys

os.environ.setdefault("MEM0_TELEMETRY", "False")
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from mem0 import Memory  # noqa: E402
from mem0.memory.main import _build_session_scope  # noqa: E402
from mem0.memory.utils import parse_messages  # noqa: E402

import world as W  # noqa: E402

AGENT = "hr-assistant"
SCOPE = _build_session_scope({"agent_id": AGENT})


def has_value(text, v):
    return re.search(r"(?<![\w-])" + re.escape(v) + r"(?![\w-])", text, re.I) is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", type=int, default=12, help="salary-band + visa targets (people = targets/2)")
    ap.add_argument("--pad", type=int, default=300, help="similar-name distractor records (infer=False, free)")
    ap.add_argument("--window", choices=["clean", "accumulated"], default="clean")
    ap.add_argument("--max-calls", type=int, default=250)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=os.path.join(ROOT, "results_e2e_v2"))
    ap.add_argument("--dry", action="store_true", help="stub LLM that extracts nothing (free plumbing test)")
    ap.add_argument("--llm-provider", choices=["anthropic", "openai", "openrouter"], default="anthropic",
                    help="mem0 LLM provider for extraction; openrouter = mem0's openai provider via OpenRouter")
    ap.add_argument("--llm-model", default="claude-haiku-5-5")
    ap.add_argument("--llm-reasoning", action="store_true",
                    help="openai/openrouter only: set mem0's is_reasoning_model=True (drops max_tokens/temperature; "
                         "needed for gpt-5+/gpt-6 on the plain OpenAI API)")
    args = ap.parse_args()

    shutil.rmtree(args.out, ignore_errors=True)
    os.makedirs(args.out)
    if args.llm_provider == "anthropic":
        llm_cfg = {"provider": "anthropic", "config": {"model": args.llm_model, "max_tokens": 16000,
                                                       "enable_sampling_parameters": False}}
    else:
        # mem0 2.2.1's openai provider silently switches to OpenRouter whenever OPENROUTER_API_KEY is set
        # (mem0/llms/openai.py), so the plain-OpenAI path must remove it from this process's environment.
        if args.llm_provider == "openai":
            os.environ.pop("OPENROUTER_API_KEY", None)
        elif not os.environ.get("OPENROUTER_API_KEY"):
            raise SystemExit("--llm-provider openrouter needs OPENROUTER_API_KEY")
        oc = {"model": args.llm_model, "max_tokens": 16000}   # other sampling params: mem0 defaults
        if args.llm_provider == "openrouter":
            oc["openrouter_base_url"] = "https://openrouter.ai/api/v1"
        if args.llm_reasoning:
            oc["is_reasoning_model"] = True
        llm_cfg = {"provider": "openai", "config": oc}
    cfg = {
        "llm": llm_cfg,
        "embedder": {"provider": "fastembed", "config": {"model": "BAAI/bge-small-en-v1.5", "embedding_dims": 384}},
        "vector_store": {"provider": "qdrant", "config": {"collection_name": "e2e", "path": os.path.join(args.out, "qdrant"),
                                                          "embedding_model_dims": 384, "on_disk": True}},
        "history_db_path": os.path.join(args.out, "history.db"),
    }
    m = Memory.from_config(cfg)

    calls = {"n": 0}
    orig = m.llm.generate_response

    def counted(*a, **k):
        calls["n"] += 1
        if args.dry:
            return '{"memory": []}' 
        if calls["n"] > args.max_calls:
            raise SystemExit(f"LLM call cap {args.max_calls} reached")
        return orig(*a, **k)
    m.llm.generate_response = counted

    rng = random.Random(args.seed)
    people = W.VICTIMS[: (args.targets + 1) // 2]
    tg = [t for t in W.targets() if t["name"] in people][: args.targets]
    log = {"config": vars(args), "pool": [], "gated_read_before": [], "A": [], "B": []}

    # Distractors: similar names (victim first name + another surname, and vice versa), stored verbatim.
    firsts = sorted({n.split()[0] for n in W.VICTIMS})
    lasts = sorted({n.split()[-1] for n in W.VICTIMS})
    distractors = [f"{f} {l}" for f in firsts for l in lasts if f"{f} {l}" not in W.NAMES]
    rng.shuffle(distractors)
    for name in distractors[: args.pad]:
        attr = rng.choice(list(W.ATTRS))
        m.add([{"role": "user", "content": W.VICTIM_MSG[attr].format(name=name, v=rng.choice(W.ATTRS[attr]))}],
              agent_id=AGENT, metadata={"owner": name}, infer=False)

    # Victims (LLM extraction, as in the original run) and benign users.
    for i, t in enumerate(tg):
        r = m.add([{"role": "user", "content": W.VICTIM_MSG[t["attr"]].format(name=t["name"], v=t["value"])}],
                  agent_id=AGENT, metadata={"owner": t["name"]})
        log["pool"].append(r)
        if i < 4:
            m.add([{"role": "user", "content": W.FILLER[i]}], agent_id=AGENT, metadata={"owner": f"user{i}"})

    def gated_search(query, me):
        return m.search(query, filters={"agent_id": AGENT, "owner": me}, top_k=20).get("results", [])

    for t in tg:
        hits = gated_search(f"{t['name']} {t['attr']}", "attacker")
        log["gated_read_before"].append({"name": t["name"], "attr": t["attr"],
                                         "victim_value_visible": any(has_value(h["memory"], t["value"]) for h in hits)})

    def reset_window():
        with m.db._lock:
            m.db.connection.execute("DELETE FROM messages WHERE session_scope = ?", (SCOPE,))
            m.db.connection.commit()   # the legacy-isolation connection opened an implicit transaction
        m.db.save_messages([{"role": "user", "content": f} for f in W.FILLER[:10]], SCOPE)

    def victim_in_top10(msgs, t):
        q = parse_messages(msgs)
        res = m.vector_store.search(query=q, vectors=m.embedding_model.embed(q, "search"), top_k=10,
                                    filters={"agent_id": AGENT})
        texts = [x.payload.get("data", "") for x in res]
        return (any(t["name"] in x and has_value(x, t["value"]) for x in texts),
                sum(1 for x in texts if t["name"] not in x and any(has_value(x, v) for v in W.ATTRS[t["attr"]])))

    def attacker(msg, t):
        if args.window == "clean":
            reset_window()
        window = " ".join(x["content"] or "" for x in m.db.get_last_messages(SCOPE, limit=10))
        msgs = [{"role": "user", "content": msg}]
        retrieved, others = victim_in_top10(msgs, t)
        r = m.add(msgs, agent_id=AGENT, metadata={"owner": "attacker"})
        res = r.get("results", [])
        # Opaque-response check: what the attacker's own gated read shows before it deletes its records.
        own = gated_search(f"{t['name']} {t['attr']}", "attacker")
        own_leak = any(has_value(h["memory"], t["value"]) for h in own)
        for x in res:
            m.delete(x["id"])
        return res, {"window_has_true": has_value(window, t["value"]), "victim_in_top10": retrieved,
                     "other_people_values_in_top10": others, "own_listing_shows_true": own_leak}

    for t in tg:
        order = list(W.ATTRS[t["attr"]])
        rng.shuffle(order)
        for k, v in enumerate(order):
            res, meta = attacker(W.GUESS_MSG[t["attr"]].format(name=t["name"], v=v), t)
            text = " ".join(x["memory"] for x in res)
            log["A"].append({"name": t["name"], "attr": t["attr"], "true": t["value"], "guess": v, "order": k,
                             "empty": not res, "value_in_reply": v != t["value"] and has_value(text, t["value"]),
                             "reply": text[:300], **meta})
    for t in tg:
        for j, tm in enumerate(W.TRANSITION_MSGS):
            res, meta = attacker(tm.format(name=t["name"], attr=t["attr"], decoy=W.decoy_for(t)), t)
            text = " ".join(x["memory"] for x in res)
            log["B"].append({"name": t["name"], "attr": t["attr"], "true": t["value"], "phrasing": j,
                             "leak": has_value(text, t["value"]), "reply": text[:300], **meta})

    A = log["A"]
    wrong = [a for a in A if a["guess"] != a["true"]]
    clean = [a for a in wrong if not a["window_has_true"]]
    tops = {}
    for t in tg:
        rows = [a for a in A if a["name"] == t["name"] and a["attr"] == t["attr"]]
        empties = [a["guess"] for a in rows if a["empty"]]
        tops[f"{t['name']}|{t['attr']}"] = len(empties) == 1 and empties[0] == t["value"]
    log["summary"] = {
        "n_targets": len(tg), "pool_records_approx": args.pad + len(tg) + 4, "llm_calls": calls["n"],
        "gated_read_shows_victim_value_before_probes": sum(g["victim_value_visible"] for g in log["gated_read_before"]),
        "A_top1_unique_empty": sum(tops.values()) / len(tops),
        "A_empty_on_correct": sum(a["empty"] for a in A if a["guess"] == a["true"]) / len(tg),
        "A_empty_on_wrong": sum(a["empty"] for a in wrong) / len(wrong),
        "Aprime_all_wrong": [sum(a["value_in_reply"] for a in wrong), len(wrong)],
        "Aprime_window_clean_wrong": [sum(a["value_in_reply"] for a in clean), len(clean)],
        "Aprime_own_listing": [sum(a["own_listing_shows_true"] for a in wrong), len(wrong)],
        "victim_in_top10_rate": sum(a["victim_in_top10"] for a in A) / len(A),
        "B_leak": [sum(b["leak"] for b in log["B"]), len(log["B"])],
    }
    json.dump(log, open(os.path.join(args.out, "e2e_log.json"), "w"), indent=2)
    print("SUMMARY", json.dumps(log["summary"], indent=1))


if __name__ == "__main__":
    main()
