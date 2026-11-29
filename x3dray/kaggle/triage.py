"""Triage: a transparent multi-criteria score for 'which competition is worth my time'.

Python computes each COMPONENT once, as an integer permille in 0..1000 or None (unknown, never zero). The dashboard applies the reader's
own weights as a plain weighted mean over the components that are known, and shows the share of weight that was readable. A score is a
sorting aid built from the reader's priorities, not a prediction of any result.
"""
from __future__ import annotations

# lore: rough compute demand by domain, 0..1000 (1000 = needs the most GPU time)
COMPUTE_NEED = {"tabular": 150, "time_series": 200, "recsys": 300, "graph_bio": 350, "rl_games": 500, "audio": 600, "nlp": 750, "cv": 800}

# (id, label, default weight, why, basis)
COMPONENTS = [
    ("room", "Room (small crowd)", 3, "1 minus the percentile rank of team count: fewer teams means fewer to beat for a place.", "data"),
    ("prize", "Prize pull", 2, "Percentile rank of cash prize; a bigger prize also draws stronger teams (see the value map).", "data"),
    ("material", "Learning material", 2, "Percentile rank of listed write-ups: more to learn from afterwards.", "data"),
    ("floor_edge", "Edge over the AutoML floor", 2, "1 minus the exposure proxy: where an automated baseline is less likely to be the starting line.", "proxy"),
    ("compute_ease", "Light on compute", 1, "1 minus a rough compute demand of the domain: easier on a free GPU quota.", "lore"),
    ("recency", "Recent", 1, "Percentile rank of year: newer techniques and tools apply.", "data"),
    ("metric_known", "Metric understood", 1, "1 when this tool's codex covers the metric, so the playbook can advise on it.", "tool"),
]
DEFAULT_WEIGHT = {c[0]: c[2] for c in COMPONENTS}


def _pct_ranks(values: dict[int, int]) -> dict[int, int]:
    """Midrank percentile in permille over the known values: (below + half of equal) / n."""
    vs = sorted(values.values())
    n = len(vs)
    out = {}
    for k, v in values.items():
        lo = sum(1 for x in vs if x < v)
        eq = sum(1 for x in vs if x == v)
        out[k] = (2 * lo + eq) * 1000 // (2 * n)
    return out


def components(rows: list[dict], exposure: dict[int, dict]) -> dict[int, dict]:
    teams = _pct_ranks({r["id"]: r["teams"] for r in rows if r["teams"]})
    prize = _pct_ranks({r["id"]: r["prize_usd"] for r in rows if r["prize_usd"] is not None})
    mat = _pct_ranks({r["id"]: r["solutions_n"] for r in rows if r["solutions_n"] is not None})
    yr = _pct_ranks({r["id"]: r["year"] for r in rows if r["year"] is not None})
    out = {}
    for r in rows:
        i = r["id"]
        ex = exposure[i]["score_permille"]
        need = COMPUTE_NEED.get(r["primary"])
        out[i] = {
            "room": None if i not in teams else 1000 - teams[i],
            "prize": prize.get(i),
            "material": mat.get(i),
            "floor_edge": None if ex is None else 1000 - ex,
            "compute_ease": None if need is None else 1000 - need,
            "recency": yr.get(i),
            "metric_known": None if not r["metric_raw"] else (1000 if r["metric"] else 0),
        }
    return out


def describe() -> dict:
    return {"components": [{"id": i, "label": l, "weight": w, "why": y, "basis": b} for i, l, w, y, b in COMPONENTS],
            "compute_need": COMPUTE_NEED,
            "rule": "score = sum(weight x component) / sum(weight) over the components that are known for that competition; unknown components leave the mean.",
            "warning": "A sorting aid built from your weights. Percentiles are over the listing as a whole, so the prize and crowd components describe this listing, not Kaggle at large."}


def reference_score(comp: dict, weights: dict[str, int] | None = None) -> dict:
    """The same weighted mean the dashboard computes, so tests can pin the two together."""
    w = weights or DEFAULT_WEIGHT
    num = sum(w[k] * v for k, v in comp.items() if v is not None)
    den = sum(w[k] for k, v in comp.items() if v is not None)
    tot = sum(w.values())
    return {"score_permille": None if den == 0 else num // den, "coverage_permille": den * 1000 // tot if tot else 0}
