from datetime import UTC, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from step2quant.core.models import (
    Base,
    ResearchAgentOutput,
    ResearchAudit,
    ResearchEvidence,
    ResearchExport,
    ResearchReport,
)


def test_research_report_relationships(postgresql):
    url = (
        f"postgresql+psycopg://{postgresql.info.user}:@"
        f"{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    )
    engine = create_engine(url)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        report = ResearchReport(
            report_type="company_deep_dive",
            subject_name="Tencent",
            ticker="0700",
            market="HK",
            title="Tencent 投资研究报告",
            status="draft",
            brief={"horizon": "3-5y"},
        )
        session.add(report)
        session.flush()

        evidence = ResearchEvidence(
            report_id=report.id,
            source_type="external_url",
            title="Tencent annual results",
            url="https://example.com/tencent",
            published_at=datetime(2026, 3, 20, tzinfo=UTC),
            retrieved_at=datetime(2026, 6, 25, tzinfo=UTC),
            claim="2025 revenue grew double digit",
            metric_name="revenue_growth",
            metric_value="double digit",
            metric_unit="text",
            confidence="medium",
        )
        output = ResearchAgentOutput(
            report_id=report.id,
            agent_key="buffett_persona",
            role="investor_persona",
            source_project="ai-hedge-fund",
            conclusion="watch",
            score=4,
            confidence="medium",
            content_md="好公司，但需要安全边际。",
            structured={"bull": ["cash flow"], "bear": ["regulation"]},
        )
        audit = ResearchAudit(
            report_id=report.id,
            status="warn",
            checks={"missing_financials": True},
            notes="关键财务数据不足。",
        )
        export = ResearchExport(
            report_id=report.id,
            format="md",
            file_path="tmp/research/tencent.md",
        )
        session.add_all([evidence, output, audit, export])
        session.commit()

        loaded = session.get(ResearchReport, report.id)
        assert loaded is not None
        assert loaded.agent_outputs[0].agent_key == "buffett_persona"
        assert loaded.evidence_items[0].title == "Tencent annual results"
        assert loaded.evidence_items[0].retrieved_at == datetime(2026, 6, 25, tzinfo=UTC)
        assert loaded.evidence_items[0].metric_unit == "text"
        assert loaded.audits[0].status == "warn"
        assert loaded.exports[0].format == "md"


def test_agent_output_accepts_long_conclusion_from_real_llm(postgresql):
    # Real LLMs return prose in "conclusion", far longer than a short enum. The
    # column must hold it instead of raising StringDataRightTruncation.
    url = (
        f"postgresql+psycopg://{postgresql.info.user}:@"
        f"{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    )
    engine = create_engine(url)
    Base.metadata.create_all(engine)

    long_conclusion = "腾讯在2026年第一季度保持稳健增长，总收入达1965亿元人民币" * 5

    with Session(engine) as session:
        report = ResearchReport(
            report_type="company_deep_dive",
            subject_name="Tencent",
            title="Tencent 投资研究报告",
            status="generating",
            brief={},
        )
        session.add(report)
        session.flush()
        session.add(
            ResearchAgentOutput(
                report_id=report.id,
                agent_key="evidence_analyst",
                role="specialist",
                source_project="step2quant",
                conclusion=long_conclusion,
                score=85,
                confidence="medium",
                content_md="…",
                structured={},
            )
        )
        session.commit()

        loaded = session.get(ResearchReport, report.id)
        assert loaded.agent_outputs[0].conclusion == long_conclusion
