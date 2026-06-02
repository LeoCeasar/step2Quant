import uuid

from step2quant.future.interfaces import (
    AiResult,
    ArticleProcessor,
    Backtester,
    Reporter,
    StrategyEmitter,
)


def test_dummy_satisfies_article_processor():
    class Dummy:
        def process(self, article_id: uuid.UUID): return None
    d: ArticleProcessor = Dummy()
    assert d.process(uuid.uuid4()) is None


def test_protocols_exist_and_are_importable():
    for p in (ArticleProcessor, AiResult, StrategyEmitter, Backtester, Reporter):
        assert p.__name__ in {"ArticleProcessor", "AiResult", "StrategyEmitter",
                              "Backtester", "Reporter"}
