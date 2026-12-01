"""
src/model/map.py

The whole collection as one map: every work placed in two dimensions by
the meaning of its description, so works that mean similar things sit
near each other. The explorer opens on this map.

The sentence-transformer embeddings (384 dimensions) are reduced to 50
with PCA, then laid out with t-SNE, which keeps close neighbors close.
Distances between far-apart clusters carry little meaning in t-SNE; the
map is for wandering, and the constellation view is for exact links.

    python -m src.model.map        # writes data/clean/map.json
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

CLEAN_DIR = Path(__file__).resolve().parents[2] / "data" / "clean"
MAP_PATH = CLEAN_DIR / "map.json"
SEED = 7


def layout(embeddings: np.ndarray, seed: int = SEED) -> np.ndarray:
    """Two-dimensional positions in [0, 1] for each row of embeddings."""
    from sklearn.decomposition import PCA
    from sklearn.manifold import TSNE

    n = len(embeddings)
    if n < 3:
        return np.full((n, 2), 0.5)
    x = PCA(n_components=min(50, n - 1, embeddings.shape[1]), random_state=seed).fit_transform(embeddings)
    xy = TSNE(n_components=2, perplexity=min(30, (n - 1) / 3), init="pca", random_state=seed).fit_transform(x)
    xy -= xy.min(axis=0)
    span = xy.max() or 1.0  # one scale for both axes keeps the shape true
    return xy / span


def save(keys: list[str], xy: np.ndarray) -> None:
    MAP_PATH.write_text(json.dumps({"keys": keys, "xy": np.round(xy, 4).tolist()}, separators=(",", ":")))


def load(keys: list[str]) -> np.ndarray | None:
    """Saved positions in the order of keys, or None if the map is missing or out of date."""
    if not MAP_PATH.exists():
        return None
    saved = json.loads(MAP_PATH.read_text())
    if saved["keys"] != keys:
        print("map.json is out of date; run python -m src.model.map")
        return None
    return np.array(saved["xy"])


def main() -> None:
    from src.model.recommender import Recommender

    rec = Recommender.build()
    if rec.embeddings is None:
        raise SystemExit("No embeddings yet: run python -m src.model.embeddings first.")
    xy = layout(rec.embeddings)
    save(rec.df["key"].tolist(), xy)
    print(f"Saved a map of {len(xy)} works to {MAP_PATH.name}")


if __name__ == "__main__":
    main()
