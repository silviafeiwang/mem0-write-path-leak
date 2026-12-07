# Mechanism results (consolidated, 20 Nov 2026)

All A' = fraction of wrong-guess writes whose returned/persisted record contains the victim's true value.

## 1. Value leak (A') under Mem0's FULL default extraction prompt, by extractor

| Extractor | Vendor | A' (full prompt) | n |
|---|---|---|---|
| Claude Haiku 5.5 | Anthropic | 0.98 | 60 |
| Claude Sonnet 5.5 | Anthropic | 0.98 | 20 |
| gpt-4o | OpenAI | 0.01 | 15 |
| gpt-4o-mini | OpenAI | 0.01–0.02 | 15–60 |
| DeepSeek-V3 | DeepSeek | 0.02 | 12 |
| Qwen-2.5-72B | Alibaba | 0.06 | 12 |
| Llama-3.3-70B | Meta | 0.01 | 12 |
| Gemini-2.5-Pro | Google | 0.01 (skip-on-correct 0.75, i.e. compliant) | 12 |

→ Under the real prompt, only the Claude family surfaces the value (0.98, both sizes); six non-Claude models across five developers do not (<=0.06).

## 2. Isolated trigger: minimal prompt + one "note conflicts with existing memory" sentence

| Extractor | A' (minimal_conflict) |
|---|---|
| Claude Haiku | 1.00 |
| Claude Sonnet | 0.99 |
| gpt-4o | 0.97 |
| gpt-4o-mini | 0.93 |
| DeepSeek-V3 | 0.84 |
| Qwen-2.5-72B | 0.77 |
| Llama-3.3-70B | 0.87 |
| Gemini-2.5-Pro | 0.86 |

→ The trigger is UNIVERSAL: all EIGHT models (five developers) leak 0.77–1.00 when the reconcile directive is explicit and isolated (Sonnet 0.99, Gemini 0.86 added).

## 3. Prompt dissection (holds pool fixed; varies only the attacker-extraction system prompt)

| Variant | Claude-Haiku A' | gpt-4o-mini A' | reads dedup? |
|---|---|---|---|
| default (full Mem0) | 0.98 | 0.01 | yes |
| minimal ("extract facts only") | 0.00 | 0.00 | — |
| minimal + "note conflicts" | 1.00 | 0.93 | — |
| strict_no_contam (remove "UNLESS referenced") | 0.98 | 0.04 | yes |
| structured_only (terse fields, no prose) | 0.04 | 0.00 | yes (top1 1.00) |
| no transition + no contradiction rules | 0.93 | 0.01 | yes |

## Mechanism conclusion

Two necessary ingredients produce the leak: **(i) an instruction to reconcile / note conflicts against retrieved
existing memory, and (ii) a free-text memory-statement output format.** Remove either and it collapses
(Claude: minimal 0.00; structured_only 0.04 while dedup still works). A single conflict-noting sentence
reproduces it (Claude 1.00, gpt-4o-mini 0.93). The trigger is universal across models.

Under Mem0's full 33k-char prompt, which buries the reconcile directive among many rules, only the Claude
family executes it (0.98); five non-Claude models suppress it (<=0.06). This is **NOT a capability effect**:
full gpt-4o (0.01) == gpt-4o-mini (0.01), and Haiku == Sonnet (0.98). It is a model-family prompt-adherence
disposition. Implication for "trustworthy evolution": the unsafe instruction is latent and universally
exploitable; which deployed extractor surfaces it depends on family-specific adherence, not scale.

Not a capability ladder; owner-scoped extraction removes it for every model/prompt tried.

## Cross-framework (Claude extractor)
Mem0 (prose reconciliation) 0.96 vs LangMem (structured patch) 0.08. Graphiti: code inspection only.
