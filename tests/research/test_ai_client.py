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
            json={
                "choices": [
                    {"message": {"content": '{"conclusion":"watch","content_md":"真实分析"}'}}
                ]
            },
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
            json={
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"conclusion":"buy","score":7,"confidence":"high",'
                                '"content_md":"真实分析"}'
                            )
                        }
                    }
                ]
            },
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
