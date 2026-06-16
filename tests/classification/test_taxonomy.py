from step2quant.classification.taxonomy import load_category_taxonomy


def test_load_category_taxonomy_maps_category_to_assets(tmp_path):
    path = tmp_path / "categories.yaml"
    path.write_text(
        """
categories:
  crypto_regulation:
    name_zh: 加密监管
    asset_scope: [crypto, us_equity]
    event_type: regulation
    regime_weight: 9
""",
        encoding="utf-8",
    )

    taxonomy = load_category_taxonomy(path)

    assert taxonomy["crypto_regulation"].name_zh == "加密监管"
    assert taxonomy["crypto_regulation"].asset_scope == ["crypto", "us_equity"]
    assert taxonomy["crypto_regulation"].regime_weight == 9
