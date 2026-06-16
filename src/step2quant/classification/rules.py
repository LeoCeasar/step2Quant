from dataclasses import dataclass
from pathlib import Path

from step2quant.classification.taxonomy import CategoryDef, load_category_taxonomy

DEFAULT_TAXONOMY_PATH = Path("config/categories.yaml")


@dataclass(frozen=True)
class ClassificationResult:
    category: str
    confidence: float
    matched_keywords: list[str]


def classify_title(
    title: str,
    *,
    taxonomy: dict[str, CategoryDef] | None = None,
) -> ClassificationResult:
    taxonomy = taxonomy or load_category_taxonomy(DEFAULT_TAXONOMY_PATH)
    text = title.casefold()
    best = ClassificationResult(category="other", confidence=0.0, matched_keywords=[])

    for slug, category in taxonomy.items():
        matches = [keyword for keyword in category.keywords if keyword.casefold() in text]
        if not matches:
            continue

        confidence = min(
            1.0,
            (len(matches) / max(len(category.keywords), 1)) + category.regime_weight / 20,
        )
        if confidence > best.confidence:
            best = ClassificationResult(
                category=slug,
                confidence=confidence,
                matched_keywords=matches,
            )

    return best
