from __future__ import annotations


def render_sentiment_section(sentiment: dict | None) -> str:
    if not sentiment:
        return "暂无市场情绪数据，需补充近期新闻与分析师预期。"
    drivers = "；".join(sentiment.get("drivers", [])) or "-"
    contradictions = "；".join(sentiment.get("contradictions", [])) or "无"
    label = sentiment.get("sentiment_label", "-")
    score = sentiment.get("score", 0)
    return (
        f"- 情绪标签：{label}（score {score}）\n"
        f"- 数据窗口：{sentiment.get('window_start', '-')} ~ {sentiment.get('window_end', '-')}\n"
        f"- 过期时间：{sentiment.get('expires_at', '-')}\n"
        f"- 驱动因素：{drivers}\n"
        f"- 矛盾信号：{contradictions}"
    )


def render_specialist_context(
    report_type: str, specialist: dict | None, *, subject_name: str
) -> dict:
    """Map the specialist structured payload into the variables its template references."""
    ctx = {
        "subject": subject_name,
        "manager_scope": "",
        "information_richness_grade": "",
        "ranked_rows": "",
        "exposure_rows": "",
    }
    if not specialist:
        return ctx
    if report_type == "management_deep_dive":
        ctx["manager_scope"] = specialist.get("manager_scope", "")
    elif report_type == "private_company_research":
        ctx["information_richness_grade"] = specialist.get("information_richness_grade", "")
    elif report_type == "quality_screen":
        ctx["ranked_rows"] = "\n".join(
            f"| {r.get('name', '-')} | {r.get('status', '-')} | {r.get('score', '-')} |"
            for r in specialist.get("screen", [])
        )
    elif report_type == "portfolio_review":
        rows = [f"| 国家:{k} | {v} |" for k, v in specialist.get("country_exposure", {}).items()]
        rows += [f"| 行业:{k} | {v} |" for k, v in specialist.get("sector_exposure", {}).items()]
        ctx["exposure_rows"] = "\n".join(rows)
    return ctx


def _format_probability(value) -> str:
    if value is None:
        return "-"
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return str(value)
    if numeric <= 1:
        numeric *= 100
    return f"{numeric:.0f}%"


def render_valuation_section(valuation: dict | None) -> str:
    if not valuation:
        return "暂无估值数据，需补充 EPS、增速与情景假设。"
    if valuation.get("status") == "blocked":
        return "估值被阻断：缺少 EPS 等关键指标证据。"
    expected_return = ""
    if valuation.get("weighted_target_price"):
        expected_return = (
            f"- 当前价格：{valuation.get('current_price', '-')}\n"
            f"- 概率加权目标价：{valuation.get('weighted_target_price', '-')}\n"
            f"- 期望涨幅：{valuation.get('expected_upside_pct', '-')}%\n\n"
        )
    rows = "\n".join(
        f"| {s.get('name', '-')} | {s.get('target_eps', '-')} | "
        f"{s.get('target_price', '-')} | {_format_probability(s.get('probability'))} |"
        for s in valuation.get("three_scenario", [])
    ) or "| - | - | - | - |"
    comps = "\n".join(
        "| {} | {} | {} | {} |".format(
            c.get("name", "-"), c.get("metric_name", "-"),
            c.get("metric_value", "-"), c.get("source_url", "-"),
        )
        for c in valuation.get("comps", [])
    ) or "| - | - | - | - |"
    return (
        expected_return
        + "| 情景 | 目标EPS | 目标价 | 概率 |\n|---|---|---|---|\n" + rows + "\n\n"
        "| 可比公司 | 指标 | 数值 | 来源 |\n|---|---|---|---|\n" + comps
    )


def render_catalyst_section(catalysts: list[dict] | None) -> str:
    if not catalysts:
        return "暂无明确催化剂时间表，需补充财报日程、产品发布、监管节点或资本动作。"
    rows = "\n".join(
        "| {} | {} | {} | {} | {} |".format(
            item.get("event", "-"),
            item.get("expected_date", "-"),
            item.get("direction", "-"),
            item.get("impact", "-"),
            _format_probability(item.get("probability")),
        )
        for item in catalysts
    )
    return "| 事件 | 预计时间 | 方向 | 影响 | 概率 |\n|---|---|---|---|---|\n" + rows


def render_risk_matrix_section(risks: list[dict] | None) -> str:
    if not risks:
        return "暂无结构化风险矩阵，需补充风险概率、影响程度和缓释条件。"
    rows = "\n".join(
        "| {} | {} | {} | {} |".format(
            item.get("risk", "-"),
            item.get("impact", "-"),
            _format_probability(item.get("probability")),
            item.get("mitigation", "-"),
        )
        for item in risks
    )
    return "| 风险 | 影响 | 概率 | 缓释/跟踪条件 |\n|---|---|---|---|\n" + rows


def render_macro_policy_section(macro: dict | None) -> str:
    if not macro:
        return "暂无宏观与政策结论，需补充利率、流动性、监管和产业政策证据。"
    return (
        f"- 利率环境：{macro.get('rate_environment', '-')}\n"
        f"- 流动性：{macro.get('liquidity', '-')}\n"
        f"- 政策风险：{macro.get('policy_risk', '-')}\n"
        f"- 摘要：{macro.get('summary', '-')}"
    )
