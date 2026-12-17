# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "sentence-transformers==3.4.1",
#   "scikit-learn==1.6.1",
#   "rapidfuzz",
# ]
# ///
"""Similarity and distance metrics for translation evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from rapidfuzz.distance import Levenshtein
from sentence_transformers import SentenceTransformer

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    """Load and cache the SentenceTransformer model."""
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def levenshtein_sim(a: str, b: str) -> float:
    """Compute normalized Levenshtein similarity: 1 - dist / max(len(a), len(b))."""
    max_len = max(len(a), len(b))
    if max_len == 0:
        return 1.0
    dist = Levenshtein.distance(a, b)
    return 1.0 - (dist / max_len)


def cosine_sim(a: str, b: str) -> float:
    """Compute dot product of normalized paraphrase-multilingual-MiniLM-L12-v2 embeddings."""
    model = _get_model()
    embeddings = model.encode([a, b], normalize_embeddings=True)
    return float(embeddings[0] @ embeddings[1])


def evaluate_pair(a: str, b: str) -> dict[str, float]:
    """Return levenshtein_sim, cosine_sim, and cosine_dist for a text pair."""
    lev = levenshtein_sim(a, b)
    cos = cosine_sim(a, b)
    return {
        "levenshtein_sim": round(lev, 6),
        "cosine_sim": round(cos, 6),
        "cosine_dist": round(1.0 - cos, 6),
    }


def main() -> None:
    """CLI entry point: compare two files and print JSON metrics."""
    parser = argparse.ArgumentParser(description="Compute text similarity metrics.")
    parser.add_argument("file_a", type=Path, help="First text file")
    parser.add_argument("file_b", type=Path, help="Second text file")
    args = parser.parse_args()

    text_a = args.file_a.read_text(encoding="utf-8")
    text_b = args.file_b.read_text(encoding="utf-8")
    print(json.dumps(evaluate_pair(text_a, text_b), indent=2))


if __name__ == "__main__":
    main()
