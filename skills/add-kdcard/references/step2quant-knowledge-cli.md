# step2Quant Knowledge CLI Reference

Use from repo root:

```bash
uv run step2quant-knowledge domain list
uv run step2quant-knowledge topic list
uv run step2quant-knowledge type list
uv run step2quant-knowledge import <dir>
uv run step2quant-knowledge card list --domain <domain> --topic <topic>
```

Markdown tree format:

```text
knowledge/
  <domain>/
    <topic>/
      <title>.md
```

Card file:

```markdown
---
title: <title>
card_type: basic
structured: {}
sort_order: 0
---
# <title>

...
```

Import semantics:

- Upsert by slug within parent.
- Unknown `card_type` fails. Run `type add` first if needed.
- Import never deletes missing files.
- Body text is stored as Markdown verbatim.
