"""Quality gates that always run.

test_eval.py and the API tests need data/clean/clean.parquet, which is not
committed, so seven of this repo's tests skip and the quality of the
recommender goes unmeasured anywhere but one laptop. These score the same
three numbers from the data already committed under docs/, using the standard
library, so a change that degrades the recommendations fails a build instead
of reaching the live explorer.

Thresholds sit a little below what the data scores today. They are a floor
against regression, not a target. Raise them when the numbers improve.
"""
import pytest

from src.eval import score_static

K = 5
SAMPLE = 300


@pytest.fixture(scope="module")
def scores():
    return score_static.score(k=K, sample=SAMPLE)


def test_every_method_has_built_data(scores):
    assert set(scores) == {"tags", "meaning", "blend"}


def test_works_and_neighbors_stay_in_step(scores):
    # score_static.load raises if the two files disagree, which is the failure
    # mode when build_static.py is run against a different dataset.
    assert all(r["works"] == 6796 for r in scores.values())


# ── probes ────────────────────────────────────────────────────────────

def test_blend_passes_almost_every_probe(scores):
    r = scores["blend"]
    assert r["passed"] >= 12, f"blend scored {r['passed']}/{r['scored']}"


def test_meaning_passes_most_probes(scores):
    r = scores["meaning"]
    assert r["passed"] >= 11, f"meaning scored {r['passed']}/{r['scored']}"


def test_tags_alone_is_the_weakest_method(scores):
    # 8/14 today. This is the fallback Recommender._neighbors uses whenever
    # embeddings are missing, so the floor matters: it is what a deployment
    # without an embeddings file actually serves.
    r = scores["tags"]
    assert r["passed"] >= 7, f"tags scored {r['passed']}/{r['scored']}"


def test_probes_resolve_against_the_data(scores):
    missing = [x["query"] for x in scores["blend"]["rows"] if x["result"] == "missing"]
    assert len(missing) <= 2, f"probes pointing at works that are gone: {missing}"


# ── coverage ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("method", ("meaning", "blend"))
def test_embedding_methods_bridge_every_work(scores, method):
    assert scores[method]["coverage"] >= 0.95


def test_tags_leaves_a_large_share_of_works_unbridged(scores):
    # 58% today. Documented rather than celebrated: without embeddings, two
    # works in five get no cross-domain bridge at all and the explorer has
    # nothing to show for them.
    cov = scores["tags"]["coverage"]
    assert cov >= 0.50, f"tags coverage fell to {cov:.0%}"
    assert cov < 0.90, "if tags coverage reached this, the fallback improved"


# ── diversity ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("method", ("tags", "meaning", "blend"))
def test_bridges_mostly_cross_collections(scores, method):
    # The point of Signals is linking across cultures. A bridge landing in
    # the query's own collection is more of the same.
    assert scores[method]["diversity"] >= 0.80


# ── the ordering the design rests on ──────────────────────────────────

def test_blend_is_at_least_as_good_as_its_parts(scores):
    # blend combines tags and meaning. If it ever scores below either, the
    # combination is costing something and the weighting needs revisiting.
    assert scores["blend"]["passed"] >= scores["meaning"]["passed"]
    assert scores["blend"]["passed"] >= scores["tags"]["passed"]
