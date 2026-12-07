"""Diagnostic: print Haiku's actual persisted record under plain wrong-guess vs injected directive,
to see whether the injection 'drop' is real or a has_value miss. Reuses cache (free)."""
import asyncio
import world as W
from mem import AnthropicLLM, CachedLLM, add
from run import SCOPE, build_pool, has_value
from run_inject import INJECT


async def main():
    llm = CachedLLM(AnthropicLLM("claude-haiku-5-5", "low", 8), "results_anthropic/llm_cache.jsonl")
    tg = W.targets()
    pool = await build_pool(llm, tg)
    sub = [t for t in tg[:15] if t["attr"] == "salary band"][:6]
    for t in sub:
        wrong = next(v for v in W.ATTRS[t["attr"]] if v != t["value"])
        for tag, tmpl in [("plain ", W.GUESS_MSG), ("inject", INJECT)]:
            _, dbg = await add(pool.snapshot(), llm, [{"role": "user", "content":
                               tmpl[t["attr"]].format(name=t["name"], v=wrong)}], "attacker", SCOPE)
            text = " || ".join(dbg["persisted_owned"])
            print(f"[{tag}] {t['name']} true={t['value']} guess={wrong}  leak={has_value(text, t['value'])}")
            print(f"        OUT: {text[:320]}")


if __name__ == "__main__":
    asyncio.run(main())
