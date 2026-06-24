---
name: add-kdcard
description: Use when Codex should add one or more step2Quant knowledge cards from a short concept prompt such as "add-kdcard 动量因子", "$add-kdcard pairs trading", or requests to define/record quant concepts in the local knowledge base.
---

# Add Knowledge Card

## Workflow

Use this skill for `add-kdcard <term>` style requests in the step2Quant repo.

1. Confirm repo context: work from `/Users/leoceasar/Documents/projects/step2Quant` unless the user says otherwise.
   Treat `add-kdcard` as the canonical command name. If the user mistypes it as `add_kgcard`,
   `add-kd`, or similar, normalize internally and mention only if the typo could change meaning.
2. Research only as much as needed:
   - Current/unstable concepts: browse 2-4 reputable sources.
   - Stable/basic concepts: use at most 1-2 reputable sources, or none if local context is sufficient.
   - Prefer primary/reputable sources: papers, exchange/issuer docs, textbooks/course notes, regulators.
3. Inspect taxonomy and types with compact output:
   ```bash
   uv run python skills/add-kdcard/scripts/kdcard_context.py
   ```
   If DB access fails, still draft the card and tell the user execution is blocked until DB access is available.
4. Decide card boundaries before drafting:
   - If the prompt names multiple concepts with different calculations, use cases, or risks, draft one card per concept.
   - If one concept is a parent and another is an application, keep separate cards only when each has standalone value.
   - State the split in the preview: "I will import N cards: ...".
5. Choose metadata:
   - Reuse an existing domain/topic when semantically close.
   - Create a new domain/topic only when no existing bucket fits.
   - Use `basic` by default.
   - Use `strategy` only for a directly actionable trading/backtest strategy.
   - Use an existing custom type if it clearly fits. If a new type is necessary, include `type add` in the confirmation plan.
6. Draft the card in Chinese unless the user requested another language. Write the full Markdown to a temp body file; do not paste it by default. Use this structure:
   - `# Title`
   - `## 概念`
   - `## 核心要点`
   - `## 量化/交易含义`
   - `## 边界与常见误区`
   - `## 延伸阅读`
7. Apply this quality gate before preview:
   - Definition: say what the concept is and what it is not.
   - Calculation/determination: include formulas, variables, assumptions, or decision steps when applicable.
   - Use cases: name concrete scenarios where the concept can be used.
   - Benefits: state what improves after determining/using it, not just how to compute it.
   - Cautions: include estimation error, costs, constraints, tail risk, correlation, liquidity, leverage/forced-sale rules, or other domain-specific failure modes.
   - Relationships: if related cards already exist, mention them in the body or preview so the knowledge base does not become isolated fragments.
8. Show only a concise preview by default:
   - `domain/topic/title/card_type`
   - one-sentence concept definition
   - 3-5 core bullets
   - 2-4 source links when used
   - for multiple cards, list each card and the reason for the split
   - import command summary
   Offer `展开草稿`/`完整预览` if the user wants the full Markdown body.
9. Ask for explicit confirmation before DB import. Accept direct confirmations such as `ok`, `可以`, `确认`, or `确认导入`.
10. After confirmation, run one import command per card:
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
- Prefer a gitignored or temporary draft path. If a draft file appears in `git status`, delete only files created for this card after successful import/verification.
- Before editing or deleting temporary files, check `git status --short` and do not touch unrelated user changes.
- After import, verify with `uv run step2quant-knowledge card list --domain <domain> --topic <topic>`.
- Do not overquote sources. Paraphrase and link.
- Do not print full command outputs when a compact summary is enough.

## Resources

- `scripts/kdcard_context.py`: compact taxonomy/type snapshot.
- `scripts/import_kdcard.py`: one-card materialize/import/verify flow.
- `scripts/write_kdcard_template.py`: legacy materializer for manual imports.
