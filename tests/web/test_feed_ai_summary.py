from step2quant.web.schemas import ArticleOut


def test_article_out_includes_ai_summary():
    assert "ai_summary" in ArticleOut.model_fields
