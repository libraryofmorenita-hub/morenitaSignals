from pathlib import Path

import pytest

from src.eval import evaluate

DATA = Path(__file__).resolve().parents[1] / "data" / "clean" / "clean.parquet"
pytestmark = pytest.mark.skipif(not DATA.exists(), reason="run the pipeline first")


def test_scorecard_runs_and_probes_resolve():
    detail = evaluate.main(["--sample", "40"])
    rows = detail["tags"]
    assert rows and all(r["result"] in ("pass", "fail", "missing") for r in rows)
    # most probes should point at works that exist in the data
    assert sum(r["result"] != "missing" for r in rows) >= len(rows) - 2
