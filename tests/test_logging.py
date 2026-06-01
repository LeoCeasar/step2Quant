import json

import structlog

from step2quant.core.logging import configure_logging


def test_logging_outputs_json_lines(capsys):
    configure_logging()
    log = structlog.get_logger()
    log.info("test.event", source="seeking_alpha", count=5)
    captured = capsys.readouterr().out.strip()
    payload = json.loads(captured)
    assert payload["event"] == "test.event"
    assert payload["source"] == "seeking_alpha"
    assert payload["count"] == 5
    assert payload["level"] == "info"
    assert "timestamp" in payload
