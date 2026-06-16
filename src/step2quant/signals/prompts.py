"""Prompt payload builders for structured article analysis."""

ARTICLE_ANALYSIS_PROMPT_VERSION = "article-analysis-v1"

ARTICLE_ANALYSIS_INSTRUCTIONS = """
You are analyzing financial news for a professional investor.
Return structured JSON only. Preserve tickers, law names, agency names, and market terms.
Assess market impact, persistence, confidence, and whether this is a regime-change candidate.
""".strip()

