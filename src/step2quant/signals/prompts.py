"""Prompt payload builders for structured article analysis."""

ARTICLE_ANALYSIS_PROMPT_VERSION = "article-analysis-v1"

ARTICLE_ANALYSIS_INSTRUCTIONS = """
You are analyzing financial news for a professional investor.
Return structured JSON only. Preserve tickers, law names, agency names, and market terms.
Assess market impact, persistence, confidence, and whether this is a regime-change candidate.
""".strip()

SUMMARY_INSTRUCTIONS = (
    "你是金融新闻摘要助手。用一到两句简体中文概括这篇文章的核心信息,"
    "保留关键主体、数字与市场含义。只返回摘要正文,不要前缀、标题或解释。"
)

