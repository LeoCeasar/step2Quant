from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATE_DIR = Path(__file__).with_name("templates")

REQUIRED_SECTIONS: dict[str, list[str]] = {
    "company_deep_dive": [
        "生意本质",
        "护城河",
        "财务与估值",
        "市场情绪",
        "风险",
        "多 Agent 分歧",
        "发布前审计",
    ],
    "earnings_update": ["业绩超预期/低预期", "管理层指引", "预期调整", "市场情绪", "投资主线影响"],
    "industry_funnel": ["市场地图", "候选公司池", "筛选表", "Top Picks", "剔除理由"],
    "ic_memo": ["决策请求", "Bull/Bear", "估值", "关键假设", "Kill Criteria"],
    "price_move": ["发生了什么", "证据", "市场情绪", "基本面影响", "行动框架"],
    "management_deep_dive": [
        "管理层背景",
        "激励与持股",
        "资本配置",
        "重大决策",
        "沟通风格",
        "治理风险",
        "接班风险",
    ],
    "private_company_research": [
        "信息丰富度评级",
        "事实、估计、假设与未知",
        "客户与付费意愿",
        "替代品与留存",
        "护城河与分发",
        "Unit Economics",
        "可比公司与估值范围",
    ],
    "quality_screen": [
        "筛选结论",
        "硬过滤器",
        "Buffett Checklist",
        "灰区与缺失数据",
        "深度研究候选",
    ],
    "portfolio_review": [
        "组合集中度",
        "国家/行业暴露",
        "Thesis Health",
        "相关风险",
        "现金缓冲",
        "观察名单",
    ],
    "thesis_tracker": [
        "原始 Thesis",
        "关键假设",
        "Kill Criteria",
        "证据更新",
        "Thesis 状态",
        "下一次复核",
    ],
    "crypto_asset_deep_dive": [
        "协议与产品",
        "链上与代币经济",
        "估值与相对指标",
        "技术面与入场区间",
        "催化剂时间表",
        "风险矩阵与否决项",
        "发布前审计",
    ],
}

TEMPLATE_NAMES: dict[str, str] = {
    "company_deep_dive": "company_deep_dive.md.j2",
    "earnings_update": "earnings_update.md.j2",
    "industry_funnel": "industry_funnel.md.j2",
    "ic_memo": "ic_memo.md.j2",
    "price_move": "price_move.md.j2",
    "management_deep_dive": "management_deep_dive.md.j2",
    "private_company_research": "private_company_research.md.j2",
    "quality_screen": "quality_screen.md.j2",
    "portfolio_review": "portfolio_review.md.j2",
    "thesis_tracker": "thesis_tracker.md.j2",
    "crypto_asset_deep_dive": "crypto_asset_deep_dive.md.j2",
}


def render_report_template(report_type: str, context: dict) -> str:
    if report_type not in TEMPLATE_NAMES:
        raise ValueError(f"unknown report template: {report_type}")
    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(default=False),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template(TEMPLATE_NAMES[report_type])
    return template.render(**context)


def audit_required_sections(report_type: str, markdown: str) -> list[str]:
    if report_type not in REQUIRED_SECTIONS:
        raise ValueError(f"unknown report template: {report_type}")
    return [
        f"missing required report section: {section}"
        for section in REQUIRED_SECTIONS[report_type]
        if section not in markdown
    ]
