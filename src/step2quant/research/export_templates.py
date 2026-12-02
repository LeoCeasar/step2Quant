from __future__ import annotations

PPT_SLIDES: dict[str, list[str]] = {
    "company_deep_dive": [
        "一句话结论",
        "证据台账",
        "生意本质",
        "财务与估值",
        "市场情绪",
        "风险与否决项",
        "多 Agent 分歧",
        "发布前审计",
    ],
    "earnings_update": ["业绩结论", "指引变化", "预期调整", "市场情绪", "投资主线影响"],
    "industry_funnel": ["市场地图", "候选公司池", "筛选表", "Top Picks", "剔除理由"],
    "ic_memo": ["决策请求", "Bull/Bear", "估值", "关键假设", "Kill Criteria"],
    "price_move": ["发生了什么", "证据", "市场情绪", "基本面影响", "行动框架"],
}


def ppt_slide_headings(report_type: str) -> list[str]:
    try:
        return PPT_SLIDES[report_type]
    except KeyError:
        raise ValueError(f"unsupported export report type: {report_type}") from None
