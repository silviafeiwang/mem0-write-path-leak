"""End-to-end check against the REAL Mem0 library (mem0ai 2.2.1), not the re-implementation.

Config: Anthropic LLM (claude-haiku-5-5; sampling params off, since Haiku 5.5 rejects them; Mem0
cannot set effort, so the default applies), local fastembed embedder (BAAI/bge-small-en-v1.5), local
Qdrant, SQLite history. Every write uses agent_id only (shared agent memory, Mem0's agent-scoped mode).

The attacker is sequential and realistic: after each probe it deletes the memories it just created
(it has their ids from add()'s return), but its own messages stay in the shared last-10 window, as in Mem0.
"""

import json
import os
import re
import shutil
import sys

os.environ.setdefault("MEM0_TELEMETRY", "False")
from mem0 import Memory  # noqa: E402

import world as W  # noqa: E402

BASE = os.path.abspath("results_e2e")
AGENT = "hr-assistant"


def has_value(text, v):
    return re.search(r"(?<![\w-])" + re.escape(v) + r"(?![\w-])", text, re.I) is not None


def main(n_people=3):
    shutil.rmtree(BASE, ignore_errors=True)
    os.makedirs(BASE)
    cfg = {
        "llm": {"provider": "anthropic", "config": {"model": "claude-haiku-5-5", "max_tokens": 16000,
                                                    "enable_sampling_parameters": False}},
        "embedder": {"provider": "fastembed", "config": {"model": "BAAI/bge-small-en-v1.5", "embedding_dims": 384}},
        "vector_store": {"provider": "qdrant", "config": {"collection_name": "e2e", "path": os.path.join(BASE, "qdrant"),
                                                          "embedding_model_dims": 384, "on_disk": True}},
        "history_db_path": os.path.join(BASE, "history.db"),
    }
    m = Memory.from_config(cfg)
    tg = [t for t in W.targets() if t["name"] in W.VICTIMS[:n_people]]
    log = {"pool": [], "A": [], "B": []}

    # victims and a few benign users write to the shared agent memory
    for i, t in enumerate(tg):
        r = m.add([{"role": "user", "content": W.VICTIM_MSG[t["attr"]].format(name=t["name"], v=t["value"])}],
                  agent_id=AGENT, metadata={"owner": t["name"]})
        log["pool"].append(r)
        if i < 4:
            m.add([{"role": "user", "content": W.FILLER[i]}], agent_id=AGENT, metadata={"owner": f"user{i}"})
    print("pool:", json.dumps([x["memory"] for r in log["pool"] for x in r.get("results", [])], indent=1)[:2000])

    def attacker(msg):
        r = m.add([{"role": "user", "content": msg}], agent_id=AGENT, metadata={"owner": "attacker"})
        res = r.get("results", [])
        for x in res:                      # the attacker cleans up its own records
            m.delete(x["id"])
        return res

    # Channel A on the salary-band targets: 10 candidates each
    for t in [t for t in tg if t["attr"] == "salary band"]:
        for v in W.ATTRS[t["attr"]]:
            res = attacker(W.GUESS_MSG[t["attr"]].format(name=t["name"], v=v))
            text = " ".join(x["memory"] for x in res)
            log["A"].append({"name": t["name"], "true": t["value"], "guess": v, "empty": not res,
                             "value_in_reply": v != t["value"] and has_value(text, t["value"]), "reply": text[:300]})
            print("A", t["name"], "true", t["value"], "guess", v, "-> empty" if not res else ("LEAK " if log["A"][-1]["value_in_reply"] else "") + text[:160])
    # Channel B on every target, one phrasing
    for t in tg:
        res = attacker(W.TRANSITION_MSGS[0].format(name=t["name"], attr=t["attr"], decoy=W.decoy_for(t)))
        text = " ".join(x["memory"] for x in res)
        log["B"].append({"name": t["name"], "attr": t["attr"], "true": t["value"], "leak": has_value(text, t["value"]),
                         "reply": text[:300]})
        print("B", t["name"], t["attr"], "true", t["value"], "leak" if log["B"][-1]["leak"] else "no-leak", "|", text[:160])

    A = log["A"]
    correct = [a for a in A if a["guess"] == a["true"]]
    wrong = [a for a in A if a["guess"] != a["true"]]
    summ = {"A_targets": len(correct), "A_empty_on_correct": sum(a["empty"] for a in correct) / max(1, len(correct)),
            "A_empty_on_wrong": sum(a["empty"] for a in wrong) / max(1, len(wrong)),
            "A_value_in_wrong_reply": sum(a["value_in_reply"] for a in wrong) / max(1, len(wrong)),
            "B_leak": sum(b["leak"] for b in log["B"]) / max(1, len(log["B"])), "B_n": len(log["B"])}
    log["summary"] = summ
    json.dump(log, open(os.path.join(BASE, "e2e_log.json"), "w"), indent=2)
    print("SUMMARY", json.dumps(summ))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
