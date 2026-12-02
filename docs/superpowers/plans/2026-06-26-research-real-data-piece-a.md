# Research Real-Data Integration — Piece A (Real AI Client) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace `FakeAIClient` with a real LLM-backed `ResearchLLMClient` (reusing the existing OpenAI-compatible `ai.*` config) so research agents produce real reasoning, while keeping graceful fallback to `FakeAIClient` when no key is configured.

**Architecture:** Add a concrete `ResearchLLMClient` in `research/ai.py` that builds the prompt via the existing `build_agent_prompt`, POSTs to the configured OpenAI-compatible endpoint, and returns raw text for the existing `run_structured_agent` to parse/validate. Enhance `build_agent_prompt` so the two special agents emit their structured fields. Wire a `_default_ai_client()` factory into `generator.py` that picks real-vs-fake based on settings.

**Tech Stack:** Python 3.12, `uv`, httpx (sync `Client` + `MockTransport` in tests), pytest.

## Global Constraints

- `research/` imports `core/` only — **never import `signals/`** (copied verbatim from spec).
- Existing 350 tests must stay green; CI/test env has no LLM key, so the default path must fall back to `FakeAIClient`.
- A single agent's LLM failure must not crash the report — `run_structured_agent` already catches `ValueError`, so `ResearchLLMClient.run_agent` must raise `ValueError` on any httpx/JSON error.
- Commit trailer required on every commit:
  `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`

---

## File Structure

- `src/step2quant/research/ai.py` — **modify**: add `ResearchLLMClient` + two private text-extraction helpers. (Currently holds `ResearchAIClient` protocol, `FakeAIClient`, `run_structured_agent`, parsing helpers.)
- `src/step2quant/research/prompts.py` — **modify**: append per-agent structured-field instructions in `build_agent_prompt`.
- `src/step2quant/research/generator.py` — **modify**: add `_default_ai_client()`, change default in `generate_report`.
- `tests/research/test_ai_client.py` — **create**: unit tests for `ResearchLLMClient` (MockTransport).
- `tests/research/test_prompts.py` — **create**: tests for the prompt enhancement.
- `tests/research/test_generator.py` — **modify**: tests for `_default_ai_client` selection.

---

### Task 1: `ResearchLLMClient` — real LLM-backed agent client

**Files:**
- Modify: `src/step2quant/research/ai.py`
- Test: `tests/research/test_ai_client.py` (create)

**Interfaces:**
- Consumes: `build_agent_prompt` (from `step2quant.research.prompts`), `ResearchAgentSpec` (from `step2quant.research.agents`), `run_structured_agent` (existing, same module).
- Produces: `ResearchLLMClient(*, api_key: str, model: str, base_url: str = "https://api.openai.com/v1", api_style: str = "chat_completions", timeout: float = 60.0, http_client: httpx.Client | None = None)` with `run_agent(*, agent, report_context, evidence_context, upstream_outputs) -> str`. Raises `ValueError` on any network/HTTP/JSON-decode error.

- [ ] **Step 1: Write the failing tests**

Create `tests/research/test_ai_client.py`:

```python
import httpx
import pytest

from step2quant.research.agents import AGENT_REGISTRY
from step2quant.research.ai import ResearchLLMClient, run_structured_agent


def _client(handler) -> ResearchLLMClient:
    return ResearchLLMClient(
        api_key="k",
        model="gpt-x",
        base_url="https://api.example.com/v1",
        api_style="chat_completions",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_run_agent_returns_chat_completion_text():
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"conclusion":"watch","content_md":"真实分析"}'}}]},
        )

    client = _client(handler)
    raw = client.run_agent(
        agent=AGENT_REGISTRY["business_quality"],
        report_context={"subject_name": "Tencent"},
        evidence_context=[],
        upstream_outputs={},
    )
    assert "真实分析" in raw
    assert captured["url"] == "https://api.example.com/v1/chat/completions"


def test_run_agent_result_parses_through_run_structured_agent():
    def handler(request):
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"conclusion":"buy","score":7,"confidence":"high","content_md":"真实分析"}'}}]},
        )

    result = run_structured_agent(
        agent=AGENT_REGISTRY["business_quality"],
        client=_client(handler),
        report_context={},
        evidence_context=[],
        upstream_outputs={},
        valid_evidence_ids=set(),
    )
    assert result.failed is False
    assert result.conclusion == "buy"
    assert result.content_md == "真实分析"


def test_run_agent_raises_value_error_on_http_500():
    def handler(request):
        return httpx.Response(500, json={"error": "boom"})

    with pytest.raises(ValueError):
        _client(handler).run_agent(
            agent=AGENT_REGISTRY["business_quality"],
            report_context={},
            evidence_context=[],
            upstream_outputs={},
        )


def test_run_agent_network_error_degrades_to_failed_agent():
    def handler(request):
        raise httpx.ConnectError("no route", request=request)

    result = run_structured_agent(
        agent=AGENT_REGISTRY["business_quality"],
        client=_client(handler),
        report_context={},
        evidence_context=[],
        upstream_outputs={},
        valid_evidence_ids=set(),
    )
    assert result.failed is True
    assert result.structured["status"] == "failed"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/research/test_ai_client.py -v`
Expected: FAIL with `ImportError: cannot import name 'ResearchLLMClient'`.

- [ ] **Step 3: Implement `ResearchLLMClient`**

In `src/step2quant/research/ai.py`, add `import httpx` to the imports at top, then add this class (place it after `FakeAIClient`):

```python
class ResearchLLMClient:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        api_style: str = "chat_completions",
        timeout: float = 60.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_style = api_style
        self._client = http_client or httpx.Client(timeout=timeout)

    def run_agent(
        self,
        *,
        agent: ResearchAgentSpec,
        report_context: dict,
        evidence_context: list[dict],
        upstream_outputs: dict[str, dict],
    ) -> str:
        prompt = build_agent_prompt(
            agent=agent,
            report_context=report_context,
            evidence_context=evidence_context,
            upstream_outputs=upstream_outputs,
        )
        try:
            if self.api_style == "responses":
                return self._call_responses(prompt)
            return self._call_chat_completions(prompt)
        except httpx.HTTPError as exc:
            raise ValueError(f"research LLM call failed: {exc}") from exc

    def _call_chat_completions(self, prompt: str) -> str:
        response = self._client.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "你是严谨的投研分析 agent。只返回一个合法 JSON 对象，"
                            "不要 markdown 代码块、不要解释。"
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0,
            },
        )
        response.raise_for_status()
        return _extract_chat_text(_decode_llm_json(response))

    def _call_responses(self, prompt: str) -> str:
        response = self._client.post(
            f"{self.base_url}/responses",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "instructions": "只返回一个合法 JSON 对象，不要解释。",
                "input": prompt,
                "store": False,
            },
        )
        response.raise_for_status()
        return _extract_responses_text(_decode_llm_json(response))
```

At the **end** of `src/step2quant/research/ai.py`, add the helpers:

```python
def _decode_llm_json(response: httpx.Response) -> dict:
    try:
        return response.json()
    except json.JSONDecodeError as exc:
        snippet = response.text[:200].strip() or "(empty response)"
        raise ValueError(f"research LLM response is not valid JSON: {snippet}") from exc


def _extract_chat_text(data: dict) -> str:
    choices = data.get("choices") or []
    if choices:
        content = (choices[0].get("message") or {}).get("content")
        if isinstance(content, str) and content:
            return content
    raise ValueError("research LLM chat completion missing message content")


def _extract_responses_text(data: dict) -> str:
    for item in data.get("output", []):
        for content in item.get("content", []):
            if content.get("type") == "output_text" and "text" in content:
                return content["text"]
    if isinstance(data.get("output_text"), str) and data["output_text"]:
        return data["output_text"]
    raise ValueError("research LLM responses payload missing output text")
```

Also add the import at the top of the file (after the existing imports):

```python
from step2quant.research.agents import ResearchAgentSpec
```

(`ResearchAgentSpec` is already imported in this module — verify; if present, skip. `build_agent_prompt` is also already imported.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/research/test_ai_client.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/ai.py tests/research/test_ai_client.py
git commit -m "feat: real ResearchLLMClient over OpenAI-compatible API

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 2: Prompt enhancement for special agents

**Files:**
- Modify: `src/step2quant/research/prompts.py`
- Test: `tests/research/test_prompts.py` (create)

**Interfaces:**
- Consumes: `build_agent_prompt` (existing signature unchanged).
- Produces: `build_agent_prompt(...)` output additionally contains `sentiment_evidence` instruction when `agent.key == "market_sentiment"`, and `eps`/`scenarios`/`comps` instructions when `agent.key == "financial_valuation"`.

- [ ] **Step 1: Write the failing tests**

Create `tests/research/test_prompts.py`:

```python
from step2quant.research.agents import AGENT_REGISTRY
from step2quant.research.prompts import build_agent_prompt


def _prompt(agent_key: str) -> str:
    return build_agent_prompt(
        agent=AGENT_REGISTRY[agent_key],
        report_context={"subject_name": "Tencent"},
        evidence_context=[],
        upstream_outputs={},
    )


def test_sentiment_agent_prompt_requests_sentiment_evidence():
    prompt = _prompt("market_sentiment")
    assert "sentiment_evidence" in prompt
    assert "observed_at" in prompt


def test_valuation_agent_prompt_requests_valuation_fields():
    prompt = _prompt("financial_valuation")
    assert "scenarios" in prompt
    assert "comps" in prompt
    assert "eps" in prompt


def test_plain_agent_prompt_omits_special_fields():
    prompt = _prompt("business_quality")
    assert "sentiment_evidence" not in prompt
    assert "scenarios" not in prompt
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/research/test_prompts.py -v`
Expected: FAIL — `sentiment_evidence`/`scenarios` not present in current prompt.

- [ ] **Step 3: Implement the prompt enhancement**

Replace the body of `build_agent_prompt` in `src/step2quant/research/prompts.py` with:

```python
def build_agent_prompt(
    *,
    agent: ResearchAgentSpec,
    report_context: dict,
    evidence_context: list[dict],
    upstream_outputs: dict[str, dict],
) -> str:
    base = (
        f"Agent: {agent.display_name}\n"
        f"Mandate: {agent.mandate}\n"
        f"Report: {report_context}\n"
        f"Evidence: {evidence_context}\n"
        f"Upstream outputs: {list(upstream_outputs)}\n"
        "Return JSON with conclusion, score, confidence, claims, risks, "
        "missing_data, and content_md."
    )
    return base + _extra_fields_instruction(agent.key)


def _extra_fields_instruction(agent_key: str) -> str:
    if agent_key == "market_sentiment":
        return (
            "\n额外返回 sentiment_evidence: 一个数组，每项含 source_type, title, "
            "tone(positive|neutral|negative), score(-1..1 的数值), "
            "observed_at(ISO8601 含时区), claim。"
        )
    if agent_key == "financial_valuation":
        return (
            "\n额外返回 eps(字符串数值)、scenarios(数组，每项含 name, growth_rate, "
            "exit_pe, years)、comps(数组，每项含 name, ticker, metric_name, "
            "metric_value, source_url)。"
        )
    return ""
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/research/test_prompts.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/prompts.py tests/research/test_prompts.py
git commit -m "feat: prompt special agents to emit sentiment/valuation fields

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 3: Wire `_default_ai_client()` into the generator

**Files:**
- Modify: `src/step2quant/research/generator.py`
- Test: `tests/research/test_generator.py` (modify — append tests)

**Interfaces:**
- Consumes: `ResearchLLMClient` (Task 1), `FakeAIClient` (existing), `load_settings` (from `step2quant.core.config`).
- Produces: `_default_ai_client() -> ResearchAIClient` — returns `ResearchLLMClient` when `settings.ai.enabled and settings.ai.api_key and settings.ai.model`, else `FakeAIClient`. `generate_report`'s default becomes `ai_client or _default_ai_client()`.

- [ ] **Step 1: Write the failing tests**

Append to `tests/research/test_generator.py`:

```python
def test_default_ai_client_is_fake_when_ai_disabled(monkeypatch):
    from step2quant.research import generator
    from step2quant.research.ai import FakeAIClient

    class _Settings:
        class ai:
            enabled = False
            api_key = ""
            model = ""
            base_url = ""
            api_style = "chat_completions"

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    assert isinstance(generator._default_ai_client(), FakeAIClient)


def test_default_ai_client_is_real_when_configured(monkeypatch):
    from step2quant.research import generator
    from step2quant.research.ai import ResearchLLMClient

    class _Settings:
        class ai:
            enabled = True
            api_key = "k"
            model = "gpt-x"
            base_url = "https://api.example.com/v1"
            api_style = "chat_completions"

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    client = generator._default_ai_client()
    assert isinstance(client, ResearchLLMClient)
    assert client.model == "gpt-x"
```

If `tests/research/test_generator.py` does not exist, create it with these two tests plus `from step2quant.research import generator` at top. (Verify first: the project has `tests/research/test_ai_runner.py` covering generator behavior; the new tests stand alone and need only the imports inside each test.)

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/research/test_generator.py -k default_ai_client -v`
Expected: FAIL — `AttributeError: module ... has no attribute '_default_ai_client'` (and `load_settings` not yet imported in generator).

- [ ] **Step 3: Implement the factory and wire it**

In `src/step2quant/research/generator.py`:

Add imports near the top:

```python
from step2quant.core.config import load_settings
from step2quant.research.ai import FakeAIClient, ResearchAIClient, ResearchLLMClient
```

(Adjust the existing `from step2quant.research.ai import FakeAIClient, ResearchAIClient` line to also import `ResearchLLMClient`.)

Add the factory above `generate_report`:

```python
def _default_ai_client() -> ResearchAIClient:
    ai = load_settings().ai
    if ai.enabled and ai.api_key and ai.model:
        return ResearchLLMClient(
            api_key=ai.api_key,
            model=ai.model,
            base_url=ai.base_url or "https://api.openai.com/v1",
            api_style=ai.api_style,
        )
    return FakeAIClient()
```

Change the client default inside `generate_report` from:

```python
        ai_client=ai_client or FakeAIClient(),
```

to:

```python
        ai_client=ai_client or _default_ai_client(),
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/research/test_generator.py -k default_ai_client -v`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/generator.py tests/research/test_generator.py
git commit -m "feat: generator selects real LLM client when ai.* configured

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 4: Full regression + lint

**Files:** none (verification only).

- [ ] **Step 1: Run the research + web suites**

Run: `uv run pytest tests/research/ tests/web/ -q`
Expected: all pass (previously 191 passed; now +9 new tests).

- [ ] **Step 2: Run the full suite (excluding health)**

Run: `uv run pytest --ignore=tests/health -q`
Expected: all pass (previously 350 passed; now +9).

- [ ] **Step 3: Lint**

Run: `uv run ruff check`
Expected: `All checks passed!`

- [ ] **Step 4: If anything fails, fix inline and re-run before proceeding.** No commit needed unless a fix changed source.

---

## Self-Review

**Spec coverage:**
- A1 `ResearchLLMClient` → Task 1 ✓ (construction, chat/responses, ValueError on httpx error).
- A2 prompt enhancement → Task 2 ✓ (sentiment_evidence; eps/scenarios/comps; plain agents unaffected).
- A3 `_default_ai_client` wiring → Task 3 ✓ (fake when disabled, real when configured).
- A4 testing → Tasks 1–3 tests + Task 4 regression ✓.
- Constraint "no research→signals import" → honored; helpers are local to `research/ai.py` ✓.
- Constraint "350 tests green / fallback to Fake" → Task 3 fallback + Task 4 regression ✓.

**Placeholder scan:** No TBD/TODO; all code blocks complete.

**Type consistency:** `ResearchLLMClient` ctor + `run_agent` signature identical across Tasks 1 and 3; `_default_ai_client` return type `ResearchAIClient` consistent; helper names `_decode_llm_json`/`_extract_chat_text`/`_extract_responses_text` used consistently within Task 1.
