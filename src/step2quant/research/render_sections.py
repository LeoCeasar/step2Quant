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


def render_valuation_section(valuation: dict | None) -> str:
    if not valuation:
        return "暂无估值数据，需补充 EPS、增速与情景假设。"
    if valuation.get("status") == "blocked":
        return "估值被阻断：缺少 EPS 等关键指标证据。"
    rows = "\n".join(
        f"| {s.get('name', '-')} | {s.get('target_eps', '-')} | {s.get('target_price', '-')} |"
        for s in valuation.get("three_scenario", [])
    ) or "| - | - | - |"
    comps = "\n".join(
        "| {} | {} | {} | {} |".format(
            c.get("name", "-"), c.get("metric_name", "-"),
            c.get("metric_value", "-"), c.get("source_url", "-"),
        )
        for c in valuation.get("comps", [])
    ) or "| - | - | - | - |"
    return (
        "| 情景 | 目标EPS | 目标价 |\n|---|---|---|\n" + rows + "\n\n"
        "| 可比公司 | 指标 | 数值 | 来源 |\n|---|---|---|---|\n" + comps
    )
