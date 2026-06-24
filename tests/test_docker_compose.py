from pathlib import Path

import yaml


def test_pipeline_profile_has_summarizer_job():
    compose = yaml.safe_load(Path("docker-compose.yml").read_text())

    service = compose["services"]["summarizer"]

    assert service["profiles"] == ["pipeline"]
    assert service["command"] == [
        "step2quant-signals",
        "summarize-pending",
        "--limit",
        "${STEP2QUANT_SUMMARY_LIMIT:-100}",
        "--max-age-days",
        "${STEP2QUANT_SUMMARY_MAX_AGE_DAYS:-7}",
    ]
