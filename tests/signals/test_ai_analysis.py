import json

import httpx
import pytest

from step2quant.core.models import Article, ArticleAnalysis, ArticleAssetLink, Source
from step2quant.signals.ai import (
    ARTICLE_ANALYSIS_JSON_SCHEMA,
    AIAnalysisError,
    OpenAIResponsesClient,
    analyze_pending_articles,
    build_article_analysis_prompt,
    parse_article_analysis_response,
)
from step2quant.signals.scoring import score_pending_articles


class FakeClient:
    model = "fake-model"

    def __init__(self, response):
        self.response = response
        self.calls = 0

    def analyze_article(self, payload):
        self.calls += 1
        return self.response


def _seed_article(session, title="SEC approves Bitcoin ETF"):
    source = Source(slug="sec", name="SEC", adapter="rss")
    session.add(source)
    session.flush()
    article = Article(
        source_id=source.id,
        external_id=title,
        url="https://example.com/article",
        title=title,
    )
    session.add(article)
    session.flush()
    return article, source


def _ai_response(score=8):
    return {
        "title_zh": "SEC 批准比特币 ETF",
        "summary_zh": "监管批准改变机构入场通道。",
        "category": "crypto_regulation",
        "entities": ["SEC", "Bitcoin ETF"],
        "tickers": ["BTC"],
        "asset_classes": ["crypto"],
        "score_breakdown": {
            "source_reliability_score": 9,
            "market_sensitivity_score": 8,
            "novelty_score": 7,
            "persistence_score": 8,
            "cross_source_confirmation_score": 6,
            "asset_relevance_score": 8,
            "timeliness_score": 7,
        },
        "final_signal_score": score,
        "confidence": "high",
        "reasoning_zh": "官方监管事件，影响持续性较强。",
        "regime_candidate": True,
    }


def test_parse_article_analysis_response_rejects_invalid_json():
    with pytest.raises(AIAnalysisError, match="not-json"):
        parse_article_analysis_response("not-json")


def test_parse_article_analysis_response_accepts_fenced_json():
    data = parse_article_analysis_response(f"```json\n{json.dumps(_ai_response())}\n```")

    assert data["category"] == "crypto_regulation"
    assert data["final_signal_score"] == 8


def test_ai_response_is_saved_as_article_analysis(session):
    article, source = _seed_article(session)
    client = FakeClient(_ai_response())

    count = analyze_pending_articles(
        session,
        client,
        min_heuristic_score=0,
        limit=10,
        model="fake-model",
        prompt_version="test-v1",
    )
    session.commit()

    analysis = session.query(ArticleAnalysis).filter_by(article_id=article.id).one()
    assert count == 1
    assert client.calls == 1
    assert analysis.title_zh == "SEC 批准比特币 ETF"
    assert analysis.final_signal_score == 8
    assert analysis.ai_model == "fake-model"
    assert analysis.prompt_version == "test-v1"


def test_ai_analysis_creates_article_asset_links(session):
    article, _source = _seed_article(session)
    response = _ai_response()
    response["asset_links"] = [
        {
            "symbol": "BTC",
            "market": "CRYPTO",
            "asset_class": "crypto",
            "relationship": "underlying",
            "direction_hint": "bullish",
            "confidence": 0.9,
        }
    ]
    client = FakeClient(response)

    count = analyze_pending_articles(session, client, min_heuristic_score=0, limit=10)
    session.commit()

    link = session.query(ArticleAssetLink).filter_by(article_id=article.id).one()
    assert count == 1
    assert link.symbol == "BTC"
    assert link.market == "CRYPTO"
    assert link.asset_class == "crypto"
    assert link.relationship == "underlying"
    assert link.direction_hint == "bullish"
    assert link.confidence == 0.9


def test_low_heuristic_score_articles_are_skipped(session):
    _seed_article(session, title="Weekly commentary")
    client = FakeClient(_ai_response())

    count = analyze_pending_articles(session, client, min_heuristic_score=9, limit=10)

    assert count == 0
    assert client.calls == 0


def test_heuristic_scoring_does_not_block_later_ai_analysis(session):
    article, _source = _seed_article(session)
    client = FakeClient(_ai_response())

    scored = score_pending_articles(session, limit=10)
    analyzed = analyze_pending_articles(session, client, min_heuristic_score=0, limit=10)
    session.commit()

    analysis = session.query(ArticleAnalysis).filter_by(article_id=article.id).one()
    assert scored == 1
    assert analyzed == 1
    assert client.calls == 1
    assert analysis.title_zh == "SEC 批准比特币 ETF"


def test_build_article_analysis_prompt_contains_required_context(session):
    article, source = _seed_article(session)

    payload = build_article_analysis_prompt(article, source, heuristic_score=7)

    assert payload["article"]["title"] == "SEC approves Bitcoin ETF"
    assert payload["source"]["slug"] == "sec"
    assert payload["heuristic_score"] == 7


def test_openai_responses_client_posts_structured_output_request():
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        captured["auth"] = request.headers["authorization"]
        captured["json"] = json = request.read()
        assert b'"json_schema"' in json
        return httpx.Response(
            200,
            json={
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": '{"title_zh":"SEC 批准比特币 ETF",'
                                '"summary_zh":"监管批准改变机构入场通道。",'
                                '"category":"crypto_regulation",'
                                '"entities":["SEC"],'
                                '"tickers":["BTC"],'
                                '"asset_classes":["crypto"],'
                                '"score_breakdown":{'
                                '"source_reliability_score":9,'
                                '"market_sensitivity_score":8,'
                                '"novelty_score":7,'
                                '"persistence_score":8,'
                                '"cross_source_confirmation_score":6,'
                                '"asset_relevance_score":8,'
                                '"timeliness_score":7},'
                                '"final_signal_score":8,'
                                '"confidence":"high",'
                                '"reasoning_zh":"官方监管事件。",'
                                '"regime_candidate":true}',
                            }
                        ],
                    }
                ]
            },
        )

    client = OpenAIResponsesClient(
        api_key="sk-test",
        model="gpt-test",
        base_url="https://api.example.com/v1",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    data = client.analyze_article({"article": {"title": "SEC approves Bitcoin ETF"}})

    assert captured["url"] == "https://api.example.com/v1/responses"
    assert captured["auth"] == "Bearer sk-test"
    assert data["final_signal_score"] == 8


def test_openai_responses_client_can_use_chat_completions_json_mode():
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.read())
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(_ai_response())}}]},
        )

    client = OpenAIResponsesClient(
        api_key="sk-test",
        model="glm-test",
        base_url="https://api.example.com/v1",
        api_style="chat_completions",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    data = client.analyze_article({"article": {"title": "SEC approves Bitcoin ETF"}})

    assert captured["url"] == "https://api.example.com/v1/chat/completions"
    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert captured["body"]["messages"][0]["role"] == "system"
    assert captured["body"]["messages"][1]["role"] == "user"
    assert data["category"] == "crypto_regulation"


def test_openai_responses_client_rejects_non_json_provider_response():
    def handler(_request):
        return httpx.Response(200, text="")

    client = OpenAIResponsesClient(
        api_key="sk-test",
        model="gpt-test",
        base_url="https://api.example.com/v1",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(AIAnalysisError, match="provider response is not valid JSON"):
        client.analyze_article({"article": {"title": "SEC approves Bitcoin ETF"}})


def test_article_analysis_schema_has_explicit_score_breakdown_fields():
    score_schema = ARTICLE_ANALYSIS_JSON_SCHEMA["properties"]["score_breakdown"]

    assert score_schema["additionalProperties"] is False
    assert set(score_schema["required"]) == {
        "source_reliability_score",
        "market_sensitivity_score",
        "novelty_score",
        "persistence_score",
        "cross_source_confirmation_score",
        "asset_relevance_score",
        "timeliness_score",
    }
