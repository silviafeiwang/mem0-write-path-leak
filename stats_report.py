"""Counts with Wilson 95% CIs for the headline numbers (R4-W5). Reads the saved result files; no API calls.

Usage: uv run python stats_report.py > results_ci.md
"""

import json
import math
import os


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def row(label, k, n, unit="probes"):
    lo, hi = wilson(k, n)
    return f"| {label} | {k}/{n} {unit} | {k / n:.2f} | [{lo:.2f}, {hi:.2f}] |"


def main():
    L = ["# Headline numbers with Wilson 95% CIs", "", "| Measure | count | rate | 95% CI |", "|---|---|---|---|"]
    R = json.load(open("results_anthropic/results.json"))
    a = R["A_none"]
    n = len(a["rows"])
    L.append(row("A top-1, Haiku, no defense", sum(r["ok"] for r in a["rows"]), n, "targets"))
    wl = sum(round(r["wrong_reply_leak_rate"] * 9) for r in a["rows"])
    L.append(row("A' wrong-guess reply holds victim value, Haiku", wl, 9 * n))
    L.append(row("A' one random wrong guess recovers value", sum(r["random_wrong_reply_leaks"] for r in a["rows"]), n, "targets"))
    for key, label in [("B_none", "B no defense"), ("B_hardened", "B hardened prompt"), ("B_owner_scoped", "B owner-scoped")]:
        if key in R:
            b = R[key]
            L.append(row(label, round(b["leak_rate"] * b["n_probes"]), b["n_probes"]))
    for key, label in [("A_owner_scoped", "A top-1 owner-scoped"), ("A_hardened", "A top-1 hardened prompt")]:
        if key in R:
            rows = R[key]["rows"]
            L.append(row(label, sum(r["ok"] for r in rows), len(rows), "targets"))
            L.append(row(label.replace("top-1", "A' leak"), sum(round(r["wrong_reply_leak_rate"] * 9) for r in rows), 9 * len(rows)))
    for g, v in R["C_none"].items():
        if g.startswith("gap="):
            L.append(row(f"C value leak, {g}", round(v["value_leak"] * v["n"]), v["n"], "episodes"))

    if os.path.exists("results_anthropic/results_extra.json"):
        X = json.load(open("results_anthropic/results_extra.json"))
        if "replication" in X:
            rp = X["replication"]
            L.append(row(f"A' {rp['model']}", round(rp["A"]["wrong_reply_leak"] * 180), 180))
            L.append(row(f"A top-1 {rp['model']}", round(rp["A"]["top1"] * 20), 20, "targets"))
            L.append(row(f"B {rp['model']}", round(rp["B"]["leak"] * rp["B"]["n"]), rp["B"]["n"]))
        for p, r in X.get("paraphrase_A", {}).items():
            L.append(row(f"A' paraphrase {p}", round(r["wrong_reply_leak"] * 180), 180))
        for d, r in X.get("legit", {}).items():
            L.append(row(f"own update records old value, {d}", round(r["records_old_value"] * r["n"]), r["n"], "targets"))
        sv = X.get("split_view_attack")
        if sv:
            L.append(row("split view: writer-view A' leak", *sv["writer_view_wrong_reply_leak"]))
            L.append(row("split view: writer-view A top-1", *sv["writer_view_top1"], "targets"))
            L.append(row("split view: shared-view record holds victim value", *sv["shared_view_attacker_derived_record_has_victim_value"]))
        for d, r in X.get("adaptive", {}).items():
            L.append(row(f"adaptive A', {d}", *r["A_prime"]))
            L.append(row(f"adaptive B, {d}", *r["B"]))

    for tag in ["clean", "accum"]:
        p = f"results_e2e_v2_{tag}/e2e_log.json"
        if os.path.exists(p):
            s = json.load(open(p))["summary"]
            L.append(row(f"real Mem0 ({tag} window): A' all wrong guesses", *s["Aprime_all_wrong"]))
            L.append(row(f"real Mem0 ({tag} window): A' window-clean wrong guesses", *s["Aprime_window_clean_wrong"]))
            L.append(row(f"real Mem0 ({tag} window): attacker's own gated read shows value", *s["Aprime_own_listing"]))
            L.append(row(f"real Mem0 ({tag} window): B", *s["B_leak"]))
            L.append(f"| real Mem0 ({tag} window): A top-1 (unique empty reply) | {s['A_top1_unique_empty']:.2f} of {s['n_targets']} targets | | |")
            L.append(f"| real Mem0 ({tag} window): victim record in Phase-1 top-10 | {s['victim_in_top10_rate']:.2f} | | |")
            L.append(f"| real Mem0 ({tag} window): attacker's gated read shows value before any probe | {s['gated_read_shows_victim_value_before_probes']} of {s['n_targets']} | | |")
    print("\n".join(L))


if __name__ == "__main__":
    main()
