"""Score Signals from the data committed under docs/.

src/eval/evaluate.py is the fuller scorecard, but it needs data/clean/clean.parquet
and, for meaning and blend, an embeddings file. Neither is committed, so
tests/test_eval.py skips and the quality of the recommender goes unmeasured
everywhere except one laptop.

docs/data/ already carries the built artifact the static explorer serves:
works.json plus neighbors-<method>.json for every method. That is enough to
score the same three numbers, using the standard library alone, in about a
second. This runs anywhere, including CI, so a change that quietly degrades
the recommendations now fails a build instead of reaching the explorer.

    python -m src.eval.score_static
    python -m src.eval.score_static --k 5 --sample 400

Each neighbors entry is [cross_domain_bridges, nearest_any_domain], matching
tools/build_static.py, and each neighbor is [index, score].
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "docs" / "data"
PROBES = Path(__file__).with_name("probes.json")
METHODS = ("tags", "meaning", "blend")


def load(method: str):
    works = json.loads((DATA / "works.json").read_text())
    neighbors = json.loads((DATA / f"neighbors-{method}.json").read_text())
    if len(works) != len(neighbors):
        raise SystemExit(
            f"works.json has {len(works)} rows and neighbors-{method}.json has "
            f"{len(neighbors)}. Rebuild the static data with tools/build_static.py."
        )
    return works, neighbors


def find(works, query: str):
    """Row index for a key or a title, matching Recommender.find's order."""
    for i, w in enumerate(works):
        if w.get("key") == query:
            return i
    t = query.strip().lower()
    for match in (lambda s: s == t, lambda s: s.startswith(t)):
        for i, w in enumerate(works):
            if match((w.get("title") or "").strip().lower()):
                return i
    return None


def bridges(neighbors, idx: int, k: int):
    return neighbors[idx][0][:k]


def run_probes(works, neighbors, k: int):
    probes = json.loads(PROBES.read_text())["probes"]
    passed, rows = 0, []
    for p in probes:
        idx = find(works, p["query"])
        if idx is None:
            rows.append({**p, "result": "missing"})
            continue
        got = bridges(neighbors, idx, k)
        hit = any(works[j]["collection"] in p["expect"] for j, _ in got)
        passed += hit
        rows.append({**p, "result": "pass" if hit else "fail",
                     "top": [(works[j]["title"], works[j]["collection"], s)
                             for j, s in got[:3]]})
    scored = sum(r["result"] != "missing" for r in rows)
    return passed, scored, rows


def coverage(works, neighbors, k: int, sample: int, seed: int = 0):
    rnd = random.Random(seed)
    idxs = rnd.sample(range(len(works)), min(sample, len(works)))
    has = cross = total = 0
    for i in idxs:
        got = bridges(neighbors, i, k)
        has += bool(got)
        total += len(got)
        cross += sum(works[j]["collection"] != works[i]["collection"] for j, _ in got)
    return has / len(idxs), (cross / total if total else 0.0)


def score(k: int = 5, sample: int = 300):
    out = {}
    for m in METHODS:
        if not (DATA / f"neighbors-{m}.json").exists():
            continue
        works, neighbors = load(m)
        passed, scored, rows = run_probes(works, neighbors, k)
        cov, div = coverage(works, neighbors, k, sample)
        out[m] = {"passed": passed, "scored": scored, "coverage": cov,
                  "diversity": div, "rows": rows, "works": len(works)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--sample", type=int, default=300)
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args(argv)

    results = score(a.k, a.sample)
    if not results:
        raise SystemExit("No built data under docs/data. Run tools/build_static.py.")
    any_m = next(iter(results.values()))
    print(f"{any_m['works']} works, from the data committed under docs/. k={a.k}.\n")
    print(f"{'method':<9}{'probes':>10}{'coverage':>11}{'diversity':>11}")
    for m, r in results.items():
        # Built separately: nesting the same quote inside an f-string needs
        # Python 3.12, and this repo's floor is 3.11.
        tally = "{}/{}".format(r["passed"], r["scored"])
        print(f"{m:<9}{tally:>10}{r['coverage']:>10.0%}{r['diversity']:>11.0%}")

    missing = [r["query"] for r in any_m["rows"] if r["result"] == "missing"]
    if missing:
        print("\nNot in the data:", ", ".join(missing))
    for m, r in results.items():
        fails = [x for x in r["rows"] if x["result"] == "fail"]
        if fails:
            print(f"\n{m}: failing probes")
            for x in fails:
                print(f"  {x['query']}  (wanted {', '.join(x['expect'])})")
                if a.verbose:
                    for t, c, s in x["top"]:
                        print(f"      {s:.2f}  {t}  [{c}]")
    return results


if __name__ == "__main__":
    main()
