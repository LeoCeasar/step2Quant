import httpx

from step2quant.signals.ai import OpenAIResponsesClient


def test_summarize_article_returns_plain_text():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "  这是一句话中文摘要。 "}}]},
        )

    client = OpenAIResponsesClient(
        api_key="k", model="glm-test", base_url="https://api.example.com/v1",
        api_style="chat_completions",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    out = client.summarize_article({"title": "T", "url": "u"})
    assert out == "这是一句话中文摘要。"
