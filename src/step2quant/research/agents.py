from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResearchAgentSpec:
    key: str
    role: str
    display_name: str
    source_project: str
    mandate: str


AGENT_REGISTRY: dict[str, ResearchAgentSpec] = {
    "evidence_analyst": ResearchAgentSpec(
        key="evidence_analyst",
        role="specialist",
        display_name="证据分析师",
        source_project="step2quant",
        mandate="整理外部证据和本地上下文，区分事实、推断、假设和缺口。",
    ),
    "business_quality": ResearchAgentSpec(
        key="business_quality",
        role="specialist",
        display_name="生意质量分析师",
        source_project="ai-berkshire",
        mandate="按段永平/巴菲特框架分析生意本质、护城河、复购、定价权。",
    ),
    "financial_valuation": ResearchAgentSpec(
        key="financial_valuation",
        role="specialist",
        display_name="财务估值分析师",
        source_project="financial-services",
        mandate="按机构研报标准列出财务质量、估值框架、缺失数据和待验证假设。",
    ),
    "risk_red_team": ResearchAgentSpec(
        key="risk_red_team",
        role="specialist",
        display_name="风险红队",
        source_project="ai-berkshire",
        mandate="按芒格式逆向思考列出失败路径、反方论点和否决项。",
    ),
    "market_sentiment": ResearchAgentSpec(
        key="market_sentiment",
        role="specialist",
        display_name="市场情绪分析师",
        source_project="ai-hedge-fund",
        mandate="分析最近新闻 tone、分析师预期变化、关注度、价格/成交量语境和拥挤叙事风险。",
    ),
    "technical_analysis": ResearchAgentSpec(
        key="technical_analysis",
        role="specialist",
        display_name="技术面分析师",
        source_project="step2quant",
        mandate="基于价格、成交量和技术指标判断入场区间、支撑压力和止损条件；缺少行情数据时必须标记资料不足。",
    ),
    "catalyst_analyst": ResearchAgentSpec(
        key="catalyst_analyst",
        role="specialist",
        display_name="催化剂与风险矩阵分析师",
        source_project="financial-services",
        mandate="整理未来3-12个月催化剂时间表，并用概率、影响和缓释条件结构化风险矩阵。",
    ),
    "macro_policy": ResearchAgentSpec(
        key="macro_policy",
        role="specialist",
        display_name="宏观政策分析师",
        source_project="financial-services",
        mandate="分析利率、流动性、监管和产业政策对资产估值与催化剂节奏的影响。",
    ),
    "crypto_protocol": ResearchAgentSpec(
        key="crypto_protocol",
        role="specialist",
        display_name="加密协议分析师",
        source_project="financial-services",
        mandate="分析协议定位、产品使用场景、收入模型、竞争格局和开发者/用户生态。",
    ),
    "tokenomics": ResearchAgentSpec(
        key="tokenomics",
        role="specialist",
        display_name="代币经济分析师",
        source_project="financial-services",
        mandate="分析供应模型、代币用途、解锁节奏、质押/销毁机制和持有人集中度。",
    ),
    "onchain_flow": ResearchAgentSpec(
        key="onchain_flow",
        role="specialist",
        display_name="链上资金流分析师",
        source_project="step2quant",
        mandate=(
            "分析 TVL、活跃地址、交易所净流、协议收入和链上使用量；"
            "缺少链上数据时必须标记资料不足。"
        ),
    ),
    "management_quality": ResearchAgentSpec(
        key="management_quality",
        role="specialist",
        display_name="管理层质量分析师",
        source_project="ai-berkshire",
        mandate="分析管理层履历、激励、持股、资本配置、沟通风格、治理和接班风险。",
    ),
    "buffett_persona": ResearchAgentSpec(
        key="buffett_persona",
        role="persona",
        display_name="Buffett 视角",
        source_project="ai-hedge-fund",
        mandate="评估是否是好生意、好管理层、好价格。",
    ),
    "munger_persona": ResearchAgentSpec(
        key="munger_persona",
        role="persona",
        display_name="Munger 视角",
        source_project="ai-hedge-fund",
        mandate="强调反过来想、避免愚蠢、识别不可承受风险。",
    ),
    "graham_persona": ResearchAgentSpec(
        key="graham_persona",
        role="persona",
        display_name="Graham 视角",
        source_project="ai-hedge-fund",
        mandate="关注安全边际、资产质量、低估和下行保护。",
    ),
    "damodaran_persona": ResearchAgentSpec(
        key="damodaran_persona",
        role="persona",
        display_name="Damodaran 视角",
        source_project="ai-hedge-fund",
        mandate="把故事转成数字，检查估值叙事是否自洽。",
    ),
    "report_writer": ResearchAgentSpec(
        key="report_writer",
        role="synthesis",
        display_name="主笔",
        source_project="ai-berkshire",
        mandate="把所有结构化输出合成中文 Markdown 深度报告。",
    ),
    "report_auditor": ResearchAgentSpec(
        key="report_auditor",
        role="audit",
        display_name="报告审计员",
        source_project="financial-services",
        mandate="检查来源、缺口、结论一致性和发布前风险提示。",
    ),
}


def specialist_agents() -> list[ResearchAgentSpec]:
    return [agent for agent in AGENT_REGISTRY.values() if agent.role == "specialist"]


def persona_agents() -> list[ResearchAgentSpec]:
    return [agent for agent in AGENT_REGISTRY.values() if agent.role == "persona"]
