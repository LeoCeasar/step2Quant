from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from step2quant.core.models import Article, ArticleAnalysis
from step2quant.research.evidence import EvidenceCandidate


def _confidence_from_score(score: int | None) -> str:
    if score is None:
        return "low"
    if score >= 7:
        return "high"
    if score >= 4:
        return "medium"
    return "low"


class LocalArticlesEvidenceProvider:
    """Evidence from the locally collected + AI-analyzed ``articles`` table.

    Read-only over pipeline-owned tables; never writes. Matches a research
    subject against analyzed articles by ticker (``tickers`` array) or by name
    (entities array / headline text), surfacing the highest-signal items.
    """

    source_type = "local_news"

    def __init__(self, *, session: Session, limit: int = 8) -> None:
        self.session = session
        self.limit = limit
        self.warnings: list[str] = []

    def search(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
    ) -> list[EvidenceCandidate]:
        self.warnings = []
        conditions = []
        if subject_name:
            conditions.append(ArticleAnalysis.entities.contains([subject_name]))
            conditions.append(Article.title.ilike(f"%{subject_name}%"))
            conditions.append(ArticleAnalysis.title_zh.ilike(f"%{subject_name}%"))
        if ticker:
            conditions.append(ArticleAnalysis.tickers.contains([ticker.upper()]))
        if not conditions:
            return []

        stmt = (
            select(Article, ArticleAnalysis)
            .join(ArticleAnalysis, ArticleAnalysis.article_id == Article.id)
            .where(or_(*conditions))
            .order_by(
                ArticleAnalysis.final_signal_score.desc(),
                Article.published_at.desc().nullslast(),
            )
            .limit(self.limit)
        )

        now = datetime.now(UTC)
        evidence: list[EvidenceCandidate] = []
        for article, analysis in self.session.execute(stmt):
            evidence.append(
                EvidenceCandidate(
                    source_type=self.source_type,
                    title=analysis.title_zh or article.title,
                    claim=analysis.summary_zh or analysis.reasoning_zh or article.title,
                    url=article.url,
                    article_id=article.id,
                    published_at=article.published_at,
                    retrieved_at=now,
                    confidence=_confidence_from_score(analysis.final_signal_score),
                )
            )
        if not evidence:
            self.warnings.append(f"本地新闻库无匹配证据: {subject_name or ticker}")
        return evidence
