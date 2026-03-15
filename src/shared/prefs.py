from __future__ import annotations

import math
import re
from decimal import Decimal
from typing import Dict, Iterable, List

STOPWORDS = {
    "about",
    "after",
    "again",
    "also",
    "and",
    "are",
    "because",
    "been",
    "before",
    "from",
    "have",
    "into",
    "more",
    "much",
    "only",
    "over",
    "that",
    "their",
    "them",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "very",
    "with",
    "would",
}


def tokenize(text: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    return [t for t in tokens if t not in STOPWORDS]


def keyword_score(tokens: Iterable[str], weights: Dict[str, float]) -> float:
    token_list = list(tokens)
    if not token_list:
        return 0.0

    total = sum(float(weights.get(t, 0.0)) for t in token_list)
    norm = total / max(3.0, math.sqrt(len(token_list)))
    squashed = 1.0 / (1.0 + math.exp(-norm))
    return float(max(0.0, min(1.0, squashed)))


def merge_feedback(
    existing_weights: Dict[str, float],
    tokens: Iterable[str],
    signal: str,
    learning_rate: float = 0.35,
    max_abs_weight: float = 5.0,
    max_keywords: int = 500,
) -> Dict[str, float]:
    delta = learning_rate if signal == "like" else -learning_rate
    updated = dict(existing_weights)

    for tok in set(tokens):
        new_value = float(updated.get(tok, 0.0)) + delta
        updated[tok] = max(-max_abs_weight, min(max_abs_weight, new_value))

    if len(updated) > max_keywords:
        ranked = sorted(updated.items(), key=lambda kv: abs(kv[1]), reverse=True)[:max_keywords]
        updated = dict(ranked)

    return updated


def profile_text(weights: Dict[str, float], top_n: int = 25) -> str:
    if not weights:
        return "No strong preferences yet. Prefer technical, practical, low-noise content."

    ranked = sorted(weights.items(), key=lambda kv: abs(kv[1]), reverse=True)[:top_n]
    positives = [k for k, v in ranked if v > 0][: top_n // 2]
    negatives = [k for k, v in ranked if v < 0][: top_n // 2]
    return (
        f"Preferred topics: {', '.join(positives) or 'none'}.\n"
        f"Avoid topics: {', '.join(negatives) or 'none'}."
    )


def dynamodb_to_weights(raw: Dict[str, object] | None) -> Dict[str, float]:
    if not raw:
        return {}
    return {k: float(v) for k, v in raw.items()}


def weights_to_dynamodb(weights: Dict[str, float]) -> Dict[str, Decimal]:
    return {k: Decimal(f"{v:.6f}") for k, v in weights.items()}
