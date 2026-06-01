from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import pytest

from step2quant.adapters.base import RawArticle, SourceAdapter, SourceState


def test_rawarticle_is_frozen_dataclass():
    a = RawArticle(
        external_id="x", url="u", title="t",
        published_at=datetime.now(UTC), raw_meta={"k": "v"},
    )
    with pytest.raises(FrozenInstanceError):
        a.title = "changed"


def test_sourcestate_defaults_all_none():
    s = SourceState()
    assert s.etag is None and s.last_modified is None and s.last_run_at is None


def test_protocol_can_be_satisfied():
    class Dummy:
        name = "dummy"
        def fetch(self, state): return []
    d: SourceAdapter = Dummy()
    assert d.name == "dummy"
    assert list(d.fetch(SourceState())) == []
