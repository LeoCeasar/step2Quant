# 每日动态 AI 逐篇摘要 + 邮件改版 — 设计

日期: 2026-06-19

## 目标

1. 给每日动态(`articles`)的每篇文章生成一句话中文 AI 摘要(全覆盖)。
2. 每日邮件转发(notifier)中展示这些摘要。
3. 优化邮件 HTML 展示样式。
4. Web feed 页(`/feed`)展示摘要。

## 非目标

- 不改信号聚合(`signals` 分析/聚类)逻辑;摘要是独立的轻量全覆盖通道,与高分文章的
  `ArticleAnalysis.summary_zh`(重分析)解耦。
- 不让 collector 提频(每日动态仍每天抓一次)。

## 约束(必须守住)

- **耦合**:`pipeline/notifier.py` 不得 import `signals`/AI。摘要由独立步骤先写进
  Postgres 列,notifier 只读列。`signals/` 只 import `core/`。
- Web 层只读 `articles`(含新列),不写。

## 数据模型

`core/models.py` 的 `Article` 新增两列(alembic 迁移):

| 列 | 类型 | 说明 |
|---|---|---|
| `ai_summary` | `Text`, nullable | 一句话中文摘要 |
| `ai_summary_at` | `timestamptz`, nullable | 摘要生成时间(也用于"已处理"判定) |

## 摘要生成 (`signals/summary.py` + CLI)

- 客户端:复用现有 `OpenAIResponsesClient`(GLM,`chat_completions`)。新增轻量
  纯文本摘要调用 `summarize_article(payload) -> str`(简单 prompt,不走 JSON schema)。
- `summarize_pending_articles(s, client, *, limit, max_age_days=7) -> int`:
  - 选 `ai_summary IS NULL AND fetched_at >= now() - max_age_days` 的文章,按
    `published_at` 倒序,取 `limit` 篇。
  - 逐篇生成中文摘要,写 `ai_summary` + `ai_summary_at`。返回处理数。
  - `max_age_days` 同时实现"回填最近 N 天":首次运行即消化近 7 天积压;之后只盯近 7 天的
    未摘要文章,避免无限重试远古空值。
- CLI:`step2quant-signals summarize-pending --limit 100 --max-age-days 7`。
  AI 配置校验复用 `_configured_ai_client` / `_validate_ai_settings`。

## 调度(三段式)

| 任务 | 时间 | 变更 |
|---|---|---|
| collector | 06:00 | 不变 |
| **summarizer**(新 `com.step2quant.summarizer.plist`) | **06:30** | 新增,`summarize-pending --limit 100`,`RunAtLoad` |
| notifier | **07:00**(原 06:15) | 改 `com.step2quant.notifier.plist` 时间 |

摘要保真:collector 06:00 抓完后,summarizer 06:30 逐篇摘要,notifier 07:00 发出时摘要齐全。
(信号聚合 30 分钟管线不变,不掺入摘要步骤,职责清晰。)

## 邮件改版 (`notification/templates/digest.html.j2` + `digest.txt.j2`)

- 每条文章标题下显示 `ai_summary`(有则显示)。
- 整体重排:卡片式分组、来源标题更清晰、字号/层级/留白优化、移动端可读。txt 版同步加摘要。
- `renderer.py` / `DigestPayload` 无需结构改动(Article 已带 `ai_summary` 列,模板直接取)。
- 预览:dev 下邮件进 mailpit(localhost:8025)。

## Feed 展示 (`web/schemas.py` + `frontend/src/views/FeedList.vue`)

- `ArticleOut` 增加 `ai_summary: str | None`。
- `FeedList.vue` 在标题下渲染摘要(无则不显示)。`api.js` 透传,无需改。

## 测试

- `summarize_pending_articles`:TDD(postgresql fixture)——生成/写列、`max_age_days` 边界、
  幂等(已摘要跳过)、`limit` 上限。
- `summarize_article`:用假 client 验证 prompt/解析。
- notifier 渲染:含 `ai_summary` 的文章在 HTML/txt 中出现。
- `ArticleOut`:序列化含 `ai_summary`。

## 风险 / 成本

- 全覆盖摘要 ≈ 每天文章数(近期约 140/天)次 AI 调用 + 首次回填近 7 天(约数百次,一次性)。
- 用便宜的一句话 prompt 控制成本;`limit` 每轮封顶。
