import plistlib
from pathlib import Path


def _plist(name: str) -> dict:
    return plistlib.loads(Path(f"scripts/launchd/{name}").read_bytes())


def test_summarizer_runs_after_collector_before_notifier():
    collector = _plist("com.step2quant.collector.plist")["StartCalendarInterval"]
    summarizer = _plist("com.step2quant.summarizer.plist")["StartCalendarInterval"]
    notifier = _plist("com.step2quant.notifier.plist")["StartCalendarInterval"]

    assert (collector["Hour"], collector["Minute"]) == (6, 0)
    assert (summarizer["Hour"], summarizer["Minute"]) == (6, 30)
    assert (notifier["Hour"], notifier["Minute"]) == (7, 0)


def test_summarizer_does_not_run_at_install_time():
    summarizer = _plist("com.step2quant.summarizer.plist")

    assert summarizer["RunAtLoad"] is False
