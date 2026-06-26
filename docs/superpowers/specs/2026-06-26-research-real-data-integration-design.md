# Research 真实数据对接 — 设计文档

- 日期:2026-06-26
- 分支:`knowledge-cli`
- 背景:Phase 1 已把 research workbench 的各模块接通(commit `c29d22f` 等),但报告内容全部来自
  `FakeAIClient` + 占位证据 provider(`_default_providers`)。本设计实现"真实数据对接"(优先级 ②)。

## 目标与拆分

"真实数据对接"天然拆成两块、彼此独立:

- **Piece A — 真实 AI 推理**:把 `FakeAIClient` 换成真实 LLM(复用 signals 管道已有的 OpenAI 兼容
  `ai.*` 配置),让 12 个 agent 用真实推理产出结构化结论。**本轮实现。**
- **Piece B — 真实证据数据**:把占位 provider 换成真实来源(本地 `articles` 表 + 外部 web 搜索 API
  + 外部财务数据 API)。**下一轮实现**(本文档给出路线图)。

决策(已与用户确认):先 A 再 B;LLM 复用现有 `ai.*` 配置;证据来源最终覆盖本地 articles + 外部
web 搜索 + 外部财务 API 三者。

## 约束

- 遵守 CLAUDE.md 耦合规则:`research/` 只依赖 `core/`。**不 import `signals/`**(signals 是同级特性
  模块,不是 `core/` 共享层)。
- 现有 350 个测试必须保持绿色。CI/测试环境没有 LLM key,默认路径必须回退到 `FakeAIClient`。
- 单个 agent 的 LLM 调用失败不得让整张报告崩溃(现有 `run_structured_agent` 已捕获 `ValueError`
  并把该 agent 标记 failed)。

## Piece A 详细设计

### A1. `ResearchLLMClient`(`src/step2quant/research/ai.py`)

实现现有 `ResearchAIClient` 协议(`run_agent(*, agent, report_context, evidence_context,
upstream_outputs) -> str | dict`)。

- 构造器镜像 `signals/ai.py::OpenAIResponsesClient`:
  `api_key, model, base_url="https://api.openai.com/v1", api_style="chat_completions",
  timeout=60.0, http_client: httpx.Client | None`。
- `run_agent`:
  1. 用现成 `build_agent_prompt(...)` 拼出 prompt 文本。
  2. 按 `api_style` POST:
     - `chat_completions`:`messages=[{system: 指令+"只返回一个 JSON 对象"}, {user: prompt}]`,
       `response_format={"type":"json_object"}`,`temperature=0`。
     - `responses`:`instructions` + `input`,要求 JSON 输出。
  3. 返回**原始文本**(`str`)。不在此处解析——交给已有的
     `run_structured_agent → _parse_agent_payload`(已能处理 str→dict + 校验 `claims.evidence_ids`)。
- **韧性**:捕获 `httpx.HTTPError`(含 `HTTPStatusError`/`TimeoutException`/`ConnectError`)与 JSON
  解码错误,统一抛 `ValueError(f"...")`。这样现有 `run_structured_agent` 的 `except ValueError`
  会把该 agent 标记 failed,而不是让整条流水线崩。
- 文本提取小函数(`_extract_chat_text` / `_extract_responses_text`)在 `research/ai.py` 本地实现
  (约 15 行)。**有意接受与 signals/ai.py 的微小重复**,以换取不跨模块耦合;两个 client 的
  prompt/响应契约本就不同。

### A2. Prompt 增强(`src/step2quant/research/prompts.py`)

现有 `build_agent_prompt` 只要求返回 `conclusion, score, confidence, claims, risks, missing_data,
content_md`。两个特殊 agent 需要额外结构化字段,否则即便接了真实 LLM,估值/情绪面板仍为空
(对应 stage 会优雅地 warn "缺少…证据")。按 `agent.key` 追加指令:

- `market_sentiment`:额外返回
  `sentiment_evidence: [{source_type, title, tone(positive|neutral|negative), score(-1..1 数值),
  observed_at(ISO8601 含时区), claim}]`。
- `financial_valuation`:额外返回 `eps`(字符串数值)、
  `scenarios: [{name, growth_rate, exit_pe, years}]`、
  `comps: [{name, ticker, metric_name, metric_value, source_url}]`。

其余 agent 的指令不变。字段命名与 `pipeline.py` 现有读取逻辑(`raw.get("sentiment_evidence")`、
`raw.get("eps")`、`raw.get("scenarios")`、`raw.get("comps")`)严格对齐。

### A3. 接线(`src/step2quant/research/generator.py`)

新增 `_default_ai_client() -> ResearchAIClient`:

```python
def _default_ai_client() -> ResearchAIClient:
    settings = load_settings()
    ai = settings.ai
    if ai.enabled and ai.api_key and ai.model:
        return ResearchLLMClient(
            api_key=ai.api_key,
            model=ai.model,
            base_url=ai.base_url or "https://api.openai.com/v1",
            api_style=ai.api_style,
        )
    return FakeAIClient()
```

`generate_report` 默认路径由 `ai_client or FakeAIClient()` 改为 `ai_client or _default_ai_client()`。
显式传入 `ai_client` 的调用方(测试)行为不变;API/CLI 端无需改动。CI/测试无 key 时
`ai.enabled` 为假 → 回退 `FakeAIClient` → 现有 350 测试不受影响。

### A4. 测试(TDD,RED→GREEN)

新增 `tests/research/test_ai_client.py`,用 `httpx.MockTransport` 注入假响应:

1. `run_agent` 在 chat_completions 模式下,把假的 choices[0].message.content(一段 JSON 文本)
   原样返回,且经 `run_structured_agent` 能解析出 `conclusion/content_md`。
2. 网络/HTTP 错误(MockTransport 抛 `httpx.ConnectError` 或返回 500)→ `run_agent` 抛 `ValueError`;
   经 `run_structured_agent` → `AgentRunResult.failed is True`(不抛、不崩)。
3. `build_agent_prompt` 对 `market_sentiment` 含 `sentiment_evidence` 指令;对 `financial_valuation`
   含 `scenarios`/`comps`/`eps` 指令;对普通 agent 不含这些。
4. `_default_ai_client`:`ai.enabled=False` → `FakeAIClient`;配置齐全(monkeypatch `load_settings`)
   → `ResearchLLMClient`。

现有 `tests/research/`、`tests/web/` 全量回归保持绿色。

## Piece B 路线图(下一轮,不在本轮实现)

- `LocalArticlesEvidenceProvider`(`research/providers/local_articles.py`):只读 `articles` +
  `article_analysis`,按 `subject_name`/`ticker` 过滤近期已分析新闻,产出
  `EvidenceCandidate(source_type="local_news")`。零新依赖。
- 真实 `SearchClient`:走外部搜索 HTTP API(配置驱动 endpoint+key),供 `WebSearchEvidenceProvider`
  / `OfficialFilingsProvider` / `InvestorRelationsProvider` 复用。
- 真实 `FinancialMetricClient`:走外部财务数据 API,供 `FinancialMetricsProvider` 复用。
- `generator._default_providers`:按 settings/`source_registry` 组装启用的 provider;外部 key 缺失时
  回退到"仅本地 articles"。

## 验收标准(Piece A)

- `uv run pytest tests/research/ tests/web/` 全绿;`uv run pytest --ignore=tests/health` 全绿。
- `uv run ruff check` 通过。
- 当 `ai.*` 配置齐全时,生成报告的 agent 输出来自真实 LLM;配置缺失时无回归(继续走 Fake)。
- 不新增 `research/ → signals/` 的 import。
