# 每日动态 AI 逐篇摘要 + 邮件改版 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 给每篇当日文章生成一句话中文 AI 摘要,展示在 web feed 与每日邮件中,并改版邮件样式。

**Architecture:** 新增 `Article.ai_summary`/`ai_summary_at` 列;独立的 `signals` 摘要步骤(全覆盖、不走信号分析门槛)把摘要写进该列;notifier 与 web 只读该列(守住 pipeline 不 import signals 的耦合)。新增 06:30 summarizer launchd 任务,notifier 由 06:15 改 07:00。

**Tech Stack:** Python 3.12, SQLAlchemy, Alembic, Click, httpx(GLM chat_completions), Jinja2(邮件模板), Vue 3(feed), pytest + pytest-postgresql。

参考 spec: `docs/superpowers/specs/2026-06-19-daily-feed-ai-summary-design.md`

---

### Task 1: DB 列 `ai_summary` / `ai_summary_at`

**Files:**
- Modify: `src/step2quant/core/models.py`(`Article`,在 `ai_processed_at` 之后)
- Create: `migrations/versions/010_article_ai_summary.py`
- Test: `tests/test_models_ai_summary.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_models_ai_summary.py
from datetime import UTC, datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from step2quant.core.models import Article, Base, Source


def _engine(postgresql):
    url = (f"postgresql+psycopg://{postgresql.info.user}:@"
           f"{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}")
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    return eng


def test_article_persists_ai_summary(postgresql):
    eng = _engine(postgresql)
    with Session(eng) as s:
        src = Source(slug="s", name="S", adapter="rss")
        s.add(src); s.flush()
        a = Article(source_id=src.id, external_id="x", url="u", title="t",
                    ai_summary="一句话摘要", ai_summary_at=datetime.now(UTC))
        s.add(a); s.flush()
        got = s.get(Article, a.id)
        assert got.ai_summary == "一句话摘要"
        assert got.ai_summary_at is not None
```

- [ ] **Step 2: 运行,确认失败**

Run: `uv run pytest tests/test_models_ai_summary.py -q`
Expected: FAIL — `TypeError: 'ai_summary' is an invalid keyword argument for Article`

- [ ] **Step 3: 加列到模型**

在 `src/step2quant/core/models.py` 的 `Article` 中,`ai_processed_at` 列之后加:

```python
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_summary_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
```

- [ ] **Step 4: 运行,确认通过**

Run: `uv run pytest tests/test_models_ai_summary.py -q`
Expected: PASS

- [ ] **Step 5: 写迁移**

```python
# migrations/versions/010_article_ai_summary.py
"""article ai summary

Revision ID: 010
Revises: 009
Create Date: 2026-06-19 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "010"
down_revision: str | Sequence[str] | None = "009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("articles", sa.Column("ai_summary", sa.Text(), nullable=True))
    op.add_column("articles", sa.Column("ai_summary_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("articles", "ai_summary_at")
    op.drop_column("articles", "ai_summary")
```

- [ ] **Step 6: 应用迁移到本地库并校验**

Run: `uv run alembic upgrade head`
Run: `docker exec step2quant-postgres-1 psql -U step2quant -d step2quant -tAc "select column_name from information_schema.columns where table_name='articles' and column_name like 'ai_summary%'"`
Expected: 输出 `ai_summary` 和 `ai_summary_at`

- [ ] **Step 7: 提交**

```bash
git add src/step2quant/core/models.py migrations/versions/010_article_ai_summary.py tests/test_models_ai_summary.py
git commit -m "feat: add Article.ai_summary columns"
```

---

### Task 2: AI 客户端纯文本摘要方法 + prompt

**Files:**
- Modify: `src/step2quant/signals/prompts.py`(加 `SUMMARY_INSTRUCTIONS`)
- Modify: `src/step2quant/signals/ai.py`(给 `OpenAIResponsesClient` 加 `summarize_article`)
- Test: `tests/signals/test_summary_client.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/signals/test_summary_client.py
import httpx
from step2quant.signals.ai import OpenAIResponsesClient


def test_summarize_article_returns_plain_text():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "  这是一句话中文摘要。 "}}]
        })
    client = OpenAIResponsesClient(
        api_key="k", model="glm-test", base_url="https://api.example.com/v1",
        api_style="chat_completions",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    out = client.summarize_article({"title": "T", "url": "u"})
    assert out == "这是一句话中文摘要。"
```

- [ ] **Step 2: 运行,确认失败**

Run: `uv run pytest tests/signals/test_summary_client.py -q`
Expected: FAIL — `AttributeError: 'OpenAIResponsesClient' object has no attribute 'summarize_article'`

- [ ] **Step 3: 加 prompt**

在 `src/step2quant/signals/prompts.py` 末尾加:

```python
SUMMARY_INSTRUCTIONS = (
    "你是金融新闻摘要助手。用一到两句简体中文概括这篇文章的核心信息,"
    "保留关键主体、数字与市场含义。只返回摘要正文,不要前缀、标题或解释。"
)
```

- [ ] **Step 4: 加 `summarize_article` 方法**

在 `src/step2quant/signals/ai.py` 的 `OpenAIResponsesClient` 类内(`_analyze_article_with_chat_completions` 之后)加,并在文件顶部 import 处把 `SUMMARY_INSTRUCTIONS` 加入 `from step2quant.signals.prompts import (...)`:

```python
    def summarize_article(self, payload: dict) -> str:
        response = self._client.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SUMMARY_INSTRUCTIONS},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                ],
                "temperature": 0.2,
            },
        )
        response.raise_for_status()
        data = _decode_provider_json(response)
        return _extract_chat_completion_text(data).strip()
```

- [ ] **Step 5: 运行,确认通过**

Run: `uv run pytest tests/signals/test_summary_client.py -q`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/step2quant/signals/prompts.py src/step2quant/signals/ai.py tests/signals/test_summary_client.py
git commit -m "feat: add summarize_article to AI client"
```

---

### Task 3: `summarize_pending_articles`(核心摘要循环)

**Files:**
- Create: `src/step2quant/signals/summary.py`
- Test: `tests/signals/test_summarize_pending.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/signals/test_summarize_pending.py
from datetime import UTC, datetime, timedelta
from sqlalchemy import select
from step2quant.core.models import Article, Source
from step2quant.signals.summary import summarize_pending_articles


class FakeClient:
    model = "fake"
    def __init__(self):
        self.calls = 0
    def summarize_article(self, payload):
        self.calls += 1
        return f"摘要:{payload['title']}"


def _article(session, source, *, ext, fetched_at, summary=None):
    a = Article(source_id=source.id, external_id=ext, url=f"https://e/{ext}",
                title=f"T-{ext}", fetched_at=fetched_at, ai_summary=summary)
    session.add(a); session.flush()
    return a


def test_summarizes_recent_unsummarized_and_writes_columns(session):
    src = Source(slug="s", name="S", adapter="rss"); session.add(src); session.flush()
    now = datetime.now(UTC)
    fresh = _article(session, src, ext="fresh", fetched_at=now - timedelta(days=1))
    _article(session, src, ext="old", fetched_at=now - timedelta(days=30))      # 超出 max_age
    _article(session, src, ext="done", fetched_at=now, summary="已存在")        # 已摘要,跳过
    session.flush()

    n = summarize_pending_articles(session, FakeClient(), limit=10, max_age_days=7)

    assert n == 1
    got = session.get(Article, fresh.id)
    assert got.ai_summary == "摘要:T-fresh"
    assert got.ai_summary_at is not None


def test_respects_limit(session):
    src = Source(slug="s2", name="S2", adapter="rss"); session.add(src); session.flush()
    now = datetime.now(UTC)
    for i in range(5):
        _article(session, src, ext=f"a{i}", fetched_at=now - timedelta(hours=i))
    session.flush()

    n = summarize_pending_articles(session, FakeClient(), limit=2, max_age_days=7)

    assert n == 2
    remaining = session.scalars(
        select(Article).where(Article.ai_summary.is_(None))
    ).all()
    assert len(remaining) == 3
```

- [ ] **Step 2: 运行,确认失败**

Run: `uv run pytest tests/signals/test_summarize_pending.py -q`
Expected: FAIL — `ImportError: cannot import name 'summarize_pending_articles'`

- [ ] **Step 3: 实现**

```python
# src/step2quant/signals/summary.py
"""Lightweight full-coverage Chinese summaries for daily-feed articles."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from step2quant.core.models import Article, Source


class SummaryClient:
    def summarize_article(self, payload: dict) -> str: ...


def _payload(article: Article, source: Source | None) -> dict:
    return {
        "title": article.title,
        "url": article.url,
        "source": source.name if source is not None else None,
        "raw_meta": article.raw_meta,
    }


def summarize_pending_articles(
    s: Session, client: SummaryClient, *, limit: int = 100, max_age_days: int = 7
) -> int:
    cutoff = datetime.now(UTC) - timedelta(days=max_age_days)
    stmt = (
        select(Article, Source)
        .join(Source, Source.id == Article.source_id)
        .where(Article.ai_summary.is_(None), Article.fetched_at >= cutoff)
        .order_by(Article.published_at.desc().nullslast(), Article.fetched_at.desc())
        .limit(limit)
    )
    processed = 0
    for article, source in s.execute(stmt):
        summary = client.summarize_article(_payload(article, source)).strip()
        if not summary:
            continue
        article.ai_summary = summary
        article.ai_summary_at = datetime.now(UTC)
        processed += 1
    return processed
```

- [ ] **Step 4: 运行,确认通过**

Run: `uv run pytest tests/signals/test_summarize_pending.py -q`
Expected: PASS(2 passed)

- [ ] **Step 5: 提交**

```bash
git add src/step2quant/signals/summary.py tests/signals/test_summarize_pending.py
git commit -m "feat: add summarize_pending_articles"
```

---

### Task 4: CLI 命令 `summarize-pending`

**Files:**
- Modify: `src/step2quant/signals/cli.py`(加命令 + import)
- Test: `tests/signals/test_cli_summarize.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/signals/test_cli_summarize.py
from contextlib import contextmanager
from click.testing import CliRunner
from step2quant.signals import cli
from step2quant.core.config import Settings, AISettings


def test_summarize_pending_command_invokes_summarizer(monkeypatch):
    settings = Settings(ai=AISettings(enabled=True, model="m", api_key="k",
                                      base_url="https://e/v1", api_style="chat_completions"))
    monkeypatch.setattr(cli, "load_settings", lambda: settings)
    monkeypatch.setattr(cli, "create_engine_from_url", lambda _u: object())

    fake_session = object()
    @contextmanager
    def fake_scope(_engine):
        yield fake_session
    monkeypatch.setattr(cli, "session_scope", fake_scope)
    monkeypatch.setattr(cli, "_configured_ai_client", lambda _s: object())

    captured = {}
    def fake_summarize(s, client, *, limit, max_age_days):
        captured["limit"] = limit
        captured["max_age_days"] = max_age_days
        return 7
    monkeypatch.setattr(cli, "summarize_pending_articles", fake_summarize)

    result = CliRunner().invoke(cli.main, ["summarize-pending", "--limit", "30", "--max-age-days", "5"])

    assert result.exit_code == 0
    assert captured == {"limit": 30, "max_age_days": 5}
    assert "summarized 7" in result.output
```

- [ ] **Step 2: 运行,确认失败**

Run: `uv run pytest tests/signals/test_cli_summarize.py -q`
Expected: FAIL — `No such command 'summarize-pending'`(或 import 错误)

- [ ] **Step 3: 实现命令**

在 `src/step2quant/signals/cli.py` 顶部 import 处加:

```python
from step2quant.signals.summary import summarize_pending_articles
```

在 `analyze_pending` 命令之后加:

```python
@main.command("summarize-pending")
@click.option("--limit", default=100, show_default=True, type=int)
@click.option("--max-age-days", default=7, show_default=True, type=int)
def summarize_pending(limit: int, max_age_days: int) -> None:
    settings = load_settings()
    client = _configured_ai_client(settings)
    engine = create_engine_from_url(settings.db_url)
    with session_scope(engine) as s:
        count = summarize_pending_articles(
            s, client, limit=limit, max_age_days=max_age_days
        )
    click.echo(f"summarized {count} articles")
```

- [ ] **Step 4: 运行,确认通过**

Run: `uv run pytest tests/signals/test_cli_summarize.py -q`
Expected: PASS

- [ ] **Step 5: 全 signals 套件回归**

Run: `uv run pytest tests/signals/ -q`
Expected: 全绿

- [ ] **Step 6: 提交**

```bash
git add src/step2quant/signals/cli.py tests/signals/test_cli_summarize.py
git commit -m "feat: add summarize-pending CLI command"
```

---

### Task 5: 调度(summarizer plist + notifier 改时)

**Files:**
- Create: `scripts/launchd/com.step2quant.summarizer.plist`
- Modify: `scripts/launchd/com.step2quant.notifier.plist`(06:15 → 07:00)
- Modify: `scripts/launchd/install.sh`(加手动触发提示)

- [ ] **Step 1: 创建 summarizer plist**

```xml
<!-- scripts/launchd/com.step2quant.summarizer.plist -->
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.step2quant.summarizer</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/leoceasar/Documents/projects/step2Quant/.venv/bin/python</string>
        <string>-m</string>
        <string>step2quant.signals.cli</string>
        <string>summarize-pending</string>
        <string>--limit</string>
        <string>100</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/Users/leoceasar/Documents/projects/step2Quant</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>STEP2QUANT_ENV</key>
        <string>prod</string>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/opt/homebrew/bin</string>
    </dict>
    <!-- 每日动态(collector)06:00 抓取后,06:30 给当日文章逐篇摘要;notifier 07:00 发出。 -->
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key><integer>6</integer>
        <key>Minute</key><integer>30</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/Users/leoceasar/Library/Logs/step2quant/summarizer.out.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/leoceasar/Library/Logs/step2quant/summarizer.err.log</string>
    <key>RunAtLoad</key>
    <true/>
</dict>
</plist>
```

- [ ] **Step 2: 把 notifier 时间从 06:15 改 07:00**

在 `scripts/launchd/com.step2quant.notifier.plist` 把
`<key>Minute</key><integer>15</integer>` 改为 `<key>Hour</key><integer>7</integer>` +
`<key>Minute</key><integer>0</integer>`(即 Hour 7 / Minute 0)。

- [ ] **Step 3: install.sh 加触发提示**

在 `scripts/launchd/install.sh` 的 echo 块里,`com.step2quant.signals` 一行后加:

```bash
echo "  launchctl start com.step2quant.summarizer"
```

- [ ] **Step 4: 加载并手动跑一次验证(主机)**

Run:
```bash
LA="$HOME/Library/LaunchAgents"
cp scripts/launchd/com.step2quant.summarizer.plist "$LA/"
cp scripts/launchd/com.step2quant.notifier.plist "$LA/"
launchctl unload "$LA/com.step2quant.summarizer.plist" 2>/dev/null || true
launchctl load "$LA/com.step2quant.summarizer.plist"
launchctl unload "$LA/com.step2quant.notifier.plist"; launchctl load "$LA/com.step2quant.notifier.plist"
```
Expected: 无报错;`launchctl list | grep summarizer` 出现该任务

- [ ] **Step 5: 提交**

```bash
git add scripts/launchd/com.step2quant.summarizer.plist scripts/launchd/com.step2quant.notifier.plist scripts/launchd/install.sh
git commit -m "feat: schedule daily summarizer at 06:30, move notifier to 07:00"
```

---

### Task 6: Feed API 暴露 `ai_summary`

**Files:**
- Modify: `src/step2quant/web/schemas.py`(`ArticleOut`)
- Test: `tests/web/test_feed_ai_summary.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/web/test_feed_ai_summary.py
from step2quant.web.schemas import ArticleOut


def test_article_out_includes_ai_summary():
    fields = ArticleOut.model_fields
    assert "ai_summary" in fields
```

- [ ] **Step 2: 运行,确认失败**

Run: `uv run pytest tests/web/test_feed_ai_summary.py -q`
Expected: FAIL — `assert 'ai_summary' in {...}`

- [ ] **Step 3: 加字段**

在 `src/step2quant/web/schemas.py` 的 `ArticleOut` 中,`digest_sent_at` 之后加:

```python
    ai_summary: str | None = None
```

- [ ] **Step 4: 运行,确认通过**

Run: `uv run pytest tests/web/test_feed_ai_summary.py -q`
Expected: PASS

- [ ] **Step 5: web 套件回归**

Run: `uv run pytest tests/web/ -q`
Expected: 全绿

- [ ] **Step 6: 提交**

```bash
git add src/step2quant/web/schemas.py tests/web/test_feed_ai_summary.py
git commit -m "feat: expose ai_summary in feed ArticleOut"
```

---

### Task 7: Feed 前端展示摘要

**Files:**
- Modify: `frontend/src/views/FeedList.vue`

- [ ] **Step 1: 在标题下渲染摘要**

把 `frontend/src/views/FeedList.vue` 中文章 `<li>` 改为(在标题 `<a>` 之后、`.meta` 之前加摘要):

```vue
      <li v-for="a in articles" :key="a.id">
        <a :href="a.url" target="_blank" rel="noreferrer">{{ a.title }}</a>
        <p v-if="a.ai_summary" class="summary">{{ a.ai_summary }}</p>
        <span class="meta">{{ a.published_at }}</span>
        <ArticleLinkPicker :article="a" />
      </li>
```

在该组件 `<style>` 中加:

```css
.summary { margin: 4px 0; color: #444; font-size: 13px; line-height: 1.5; }
```

- [ ] **Step 2: 前端构建校验**

Run: `cd frontend && npm run build`
Expected: 构建成功,无报错

- [ ] **Step 3: 前端测试回归(若存在)**

Run: `cd frontend && npm test 2>/dev/null || echo "no frontend test script"`
Expected: 通过或无测试脚本

- [ ] **Step 4: 提交**

```bash
git add frontend/src/views/FeedList.vue
git commit -m "feat: show ai_summary in feed list"
```

---

### Task 8: 邮件模板加摘要 + 改版

**Files:**
- Modify: `src/step2quant/notification/templates/digest.html.j2`
- Modify: `src/step2quant/notification/templates/digest.txt.j2`
- Test: `tests/notification/test_digest_summary.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/notification/test_digest_summary.py
from types import SimpleNamespace
from datetime import UTC, datetime
from step2quant.notification.renderer import DigestGroup, DigestPayload, render_digest


def _article(**kw):
    base = dict(url="https://e/a", title="标题A", ai_summary="一句话摘要",
                published_at=datetime(2026, 6, 19, 8, 0, tzinfo=UTC))
    base.update(kw)
    return SimpleNamespace(**base)


def test_html_and_text_include_ai_summary():
    group = DigestGroup(source=SimpleNamespace(name="来源X"), items=[_article()])
    payload = DigestPayload(run_date="2026-06-19", groups=[group], failures=[])
    html, text = render_digest(payload)
    assert "一句话摘要" in html
    assert "一句话摘要" in text


def test_article_without_summary_still_renders():
    group = DigestGroup(source=SimpleNamespace(name="来源X"),
                        items=[_article(ai_summary=None)])
    payload = DigestPayload(run_date="2026-06-19", groups=[group], failures=[])
    html, text = render_digest(payload)
    assert "标题A" in html
```

- [ ] **Step 2: 运行,确认失败**

Run: `uv run pytest tests/notification/test_digest_summary.py -q`
Expected: FAIL — html 中无 "一句话摘要"(模板尚未渲染 ai_summary)

注:若 `tests/notification/` 无 `__init__.py`/conftest,确保目录可被 pytest 收集(项目其余 tests 目录均可直接收集,无需额外 fixture——此测试不连库)。

- [ ] **Step 3: 改 html 模板(加摘要 + 改版)**

整体替换 `src/step2quant/notification/templates/digest.html.j2`:

```jinja
<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#1a1a1a;background:#f4f5f7;margin:0;padding:16px;">
<table width="100%" cellpadding="0" cellspacing="0" border="0">
<tr><td align="center">
<table width="640" cellpadding="0" cellspacing="0" border="0" style="max-width:640px;width:100%;background:#fff;border:1px solid #e5e5e5;border-radius:12px;overflow:hidden;">
  <tr><td style="padding:24px 24px 8px;">
    <h1 style="font-size:20px;margin:0 0 4px;">step2Quant 每日动态 · {{ run_date }}</h1>
    <p style="color:#6b7280;font-size:13px;margin:0;">
      {{ total }} 篇 · {{ source_count }} 个来源{% if failures %} · {{ failures|length }} 个源失败{% endif %}
    </p>
  </td></tr>

  {% for group in groups %}
  <tr><td style="padding:8px 24px 0;">
    <h2 style="font-size:14px;color:#111827;background:#f9fafb;border-left:3px solid #0a66c2;padding:6px 10px;margin:16px 0 8px;border-radius:4px;">
      {{ group.source.name }}
      <span style="color:#9ca3af;font-weight:normal;font-size:12px;">({{ group.items|length }})</span>
    </h2>
    {% for a in group.items %}
    <div style="padding:10px 0;border-bottom:1px solid #f0f0f0;">
      <a href="{{ a.url }}" style="color:#0a66c2;text-decoration:none;font-size:15px;font-weight:600;line-height:1.4;">{{ a.title }}</a>
      {% if a.ai_summary %}
      <p style="color:#374151;font-size:13px;line-height:1.6;margin:6px 0 0;">{{ a.ai_summary }}</p>
      {% endif %}
      {% if a.published_at %}
      <span style="color:#9ca3af;font-size:12px;display:block;margin-top:4px;">{{ a.published_at.strftime("%Y-%m-%d %H:%M UTC") }}</span>
      {% endif %}
    </div>
    {% endfor %}
  </td></tr>
  {% endfor %}

  {% if failures %}
  <tr><td style="padding:8px 24px 24px;">
    <div style="background:#fff8e1;border-left:3px solid #f59e0b;padding:8px 12px;font-size:12px;color:#92400e;border-radius:4px;">
      <strong>源失败:</strong>
      {% for f in failures %}{{ f.source }} ({{ f.error_short }}){% if not loop.last %}; {% endif %}{% endfor %}
    </div>
  </td></tr>
  {% endif %}

  <tr><td style="padding:16px 24px 24px;color:#9ca3af;font-size:11px;">step2Quant · 自动生成</td></tr>
</table>
</td></tr>
</table>
</body></html>
```

- [ ] **Step 4: 改 txt 模板(加摘要)**

查看现有 `src/step2quant/notification/templates/digest.txt.j2`,在每条文章标题行下加摘要。典型实现(以现有结构为准,保持其循环变量名):

```jinja
step2Quant 每日动态 · {{ run_date }}
{{ total }} 篇 · {{ source_count }} 个来源{% if failures %} · {{ failures|length }} 个源失败{% endif %}

{% for group in groups %}== {{ group.source.name }} ({{ group.items|length }}) ==
{% for a in group.items %}- {{ a.title }}
  {{ a.url }}
{% if a.ai_summary %}  摘要:{{ a.ai_summary }}
{% endif %}{% endfor %}
{% endfor %}{% if failures %}
源失败:{% for f in failures %}{{ f.source }} ({{ f.error_short }}){% if not loop.last %}; {% endif %}{% endfor %}
{% endif %}
```

- [ ] **Step 5: 运行,确认通过**

Run: `uv run pytest tests/notification/test_digest_summary.py -q`
Expected: PASS(2 passed)

- [ ] **Step 6: 提交**

```bash
git add src/step2quant/notification/templates/digest.html.j2 src/step2quant/notification/templates/digest.txt.j2 tests/notification/test_digest_summary.py
git commit -m "feat: show ai_summary in digest email and restyle html"
```

---

### Task 9: 回填近 7 天 + 端到端验证(运行性,不提交代码)

**Files:** 无(运行命令)

- [ ] **Step 1: 全量测试套件**

Run: `uv run pytest -m "not health" -q`
Expected: 仅既有的 Playwright/example.com 网络用例失败,其余全绿

- [ ] **Step 2: 回填近 7 天摘要(主机,走 GLM)**

Run: `.venv/bin/python -m step2quant.signals.cli summarize-pending --limit 300 --max-age-days 7`
Expected: 输出 `summarized N articles`(N>0)

- [ ] **Step 3: 抽查 DB**

Run: `docker exec step2quant-postgres-1 psql -U step2quant -d step2quant -tAc "select count(*) from articles where ai_summary is not null"`
Expected: 非零

- [ ] **Step 4: feed API 含摘要**

Run: `curl -s "http://localhost:8000/api/feed/articles?limit=5" | python3 -c "import sys,json;print([a.get('ai_summary') for a in json.load(sys.stdin)])"`
Expected: 至少部分文章有摘要文本(需先 `docker compose up -d --build` 让 web 用上新 ArticleOut)

- [ ] **Step 5: 邮件预览(mailpit)**

Run: `.venv/bin/python -m step2quant.pipeline.notifier`(或 `docker compose --profile pipeline run --rm notifier`)
打开 http://localhost:8025 检查:每条文章标题下有摘要、样式正确。

注:此步会把当前未发送文章标记为已发送(`digest_sent_at`)。若只想预览不消费,先在测试库或接受该副作用。
