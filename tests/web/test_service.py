from step2quant.web import schemas


def test_card_create_defaults():
    payload = schemas.CardCreate(title="Hello World", body_md="x")
    assert payload.card_type == "basic"
    assert payload.structured == {}
    assert payload.slug is None  # optional; service will derive it


def test_domain_create_requires_name():
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        schemas.DomainCreate(name="")
