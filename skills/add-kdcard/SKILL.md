---
name: add-kdcard
description: Use when Codex should add a step2Quant knowledge card from a short concept prompt such as "add-kdcard 动量因子" or "$add-kdcard pairs trading", including concept research, taxonomy choice, concise preview, explicit confirmation, and knowledge-base import.
---

# Add Knowledge Card

## Workflow

Use this skill for `add-kdcard <term>` style requests in the step2Quant repo.

1. Confirm repo context: work from `/Users/leoceasar/Documents/projects/step2Quant` unless the user says otherwise.
2. Research only as much as needed:
   - Current/unstable concepts: browse 2-4 reputable sources.
   - Stable/basic concepts: use at most 1-2 reputable sources, or none if local context is sufficient.
   - Prefer primary/reputable sources: papers, exchange/issuer docs, textbooks/course notes, regulators.
3. Inspect taxonomy and types with compact output:
   ```bash
   uv run python skills/add-kdcard/scripts/kdcard_context.py
   ```
   If DB access fails, still draft the card and tell the user execution is blocked until DB access is available.
4. Choose metadata:
   - Reuse an existing domain/topic when semantically close.
   - Create a new domain/topic only when no existing bucket fits.
   - Use `basic` by default.
   - Use `strategy` only for a directly actionable trading/backtest strategy.
   - Use an existing custom type if it clearly fits. If a new type is necessary, include `type add` in the confirmation plan.
5. Draft the card in Chinese unless the user requested another language. Write the full Markdown to a temp body file; do not paste it by default. Use this structure:
   - `# Title`
   - `## 概念`
   - `## 核心要点`
   - `## 量化/交易含义`
   - `## 边界与常见误区`
   - `## 延伸阅读`
6. Show only a concise preview by default:
   - `domain/topic/title/card_type`
   - one-sentence concept definition
   - 3-5 core bullets
   - 2-4 source links when used
   - import command summary
   Offer `展开草稿`/`完整预览` if the user wants the full Markdown body.
7. Ask for explicit confirmation before DB import. Accept direct confirmations such as `可以`, `确认`, or `确认导入`.
8. After confirmation, run one import command:
   ```bash
   uv run python skills/add-kdcard/scripts/import_kdcard.py \
     --domain <domain> --topic <topic> --title <title> \
     --body-file <temp-body.md> --card-type <type>
   ```
   The script materializes the Markdown tree, imports it, and prints a compact verification line.

## Execution Notes

- Always keep one transaction boundary by using `import_tree`/`step2quant-knowledge import` semantics, not ad hoc SQL.
- Let the CLI derive slugs unless the user asked for specific slugs.
- If `STEP2QUANT_DB_URL` is missing, use the repo README default only after confirming a local dev DB is intended.
- If the concept is ambiguous, present 2-3 interpretation choices and ask one concise question before drafting.
- Do not overquote sources. Paraphrase and link.
- Do not print full command outputs when a compact summary is enough.

## Resources

- `scripts/kdcard_context.py`: compact taxonomy/type snapshot.
- `scripts/import_kdcard.py`: one-card materialize/import/verify flow.
- `scripts/write_kdcard_template.py`: legacy materializer for manual imports.
