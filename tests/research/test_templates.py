from step2quant.research.templates import audit_required_sections, render_report_template


def _context():
    return {
        "title": "Tencent 投资研究报告",
        "subject_name": "Tencent",
        "ticker": "0700",
        "market": "HK",
        "recommendation": "watch",
        "confidence": "medium",
        "evidence_rows": "| 1 | Annual report | 收入增长 | medium |",
        "agent_rows": "| business_quality | ai-berkshire | watch | medium |",
    }


def test_company_deep_dive_includes_required_sections():
    markdown = render_report_template("company_deep_dive", _context())

    required_sections = [
        "生意本质",
        "护城河",
        "财务与估值",
        "市场情绪",
        "风险",
        "多 Agent 分歧",
        "发布前审计",
    ]
    for section in required_sections:
        assert section in markdown


def test_earnings_update_includes_required_sections():
    markdown = render_report_template("earnings_update", _context())

    for section in ["业绩超预期/低预期", "管理层指引", "预期调整", "市场情绪", "投资主线影响"]:
        assert section in markdown


def test_industry_funnel_includes_required_sections():
    markdown = render_report_template("industry_funnel", _context())

    for section in ["市场地图", "候选公司池", "筛选表", "Top Picks", "剔除理由"]:
        assert section in markdown


def test_ic_memo_includes_required_sections():
    markdown = render_report_template("ic_memo", _context())

    for section in ["决策请求", "Bull/Bear", "估值", "关键假设", "Kill Criteria"]:
        assert section in markdown


def test_price_move_report_includes_required_sections():
    markdown = render_report_template("price_move", _context())

    for section in ["发生了什么", "证据", "市场情绪", "基本面影响", "行动框架"]:
        assert section in markdown


def test_crypto_asset_deep_dive_includes_required_sections():
    markdown = render_report_template("crypto_asset_deep_dive", _context())

    for section in [
        "协议与产品",
        "链上与代币经济",
        "估值与相对指标",
        "技术面与入场区间",
        "催化剂时间表",
        "风险矩阵与否决项",
    ]:
        assert section in markdown


def test_missing_required_sections_create_audit_warnings():
    warnings = audit_required_sections("company_deep_dive", "# Title\n\n## 生意本质\n")

    assert "missing required report section: 护城河" in warnings
    assert "missing required report section: 发布前审计" in warnings
