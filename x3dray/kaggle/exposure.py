"""AutoML-floor exposure: a declared, transparent PROXY for how likely an automated baseline is to sit near the top of a competition.

This is not a measurement. It is a weighted mean of four traits visible in the listing, each with a stated reason. A trait that cannot be
read (an unplaced domain, an unresolved metric) is unknown and leaves the mean, it is never scored zero, and the share of weight that
was readable is reported as `coverage_permille`. The proxy is falsifiable: the test that would settle it is in `FALSIFIER`.
"""
from __future__ import annotations

TABULAR_FRIENDLY = {"auc", "logloss", "rmse", "rmsle", "mae", "gini", "r2", "accuracy", "f1", "mcc", "qwk"}

# (id, weight, reason, basis)
TRAITS = [
    ("tabularity", 4, "Tabular tasks are where automated stacks and tabular foundation models are strongest; recsys, graph and time series are partly tabular; images, text, audio and games are not.", "lore"),
    ("standard_metric", 2, "A standard tabular metric (AUC, log loss, RMSE...) is what these libraries optimise directly.", "lore"),
    ("playground", 3, "Playground competitions are mostly synthetic tabular tasks with a short clock, and the reported AutoML podiums cluster there.", "lore + web"),
    ("recency", 2, "The reported AutoML podium run is 2024 onward; tools and compute were weaker before 2022.", "web"),
]
WEIGHT = {t[0]: t[1] for t in TRAITS}
FALSIFIER = ("Meta Kaggle: for each competition, the share of its top-10 public notebooks (or top-10 write-ups) that import AutoGluon, TabPFN or a similar library, "
             "then the rank correlation of that share with this proxy. A weak correlation means the proxy should be dropped.")


def traits(rec: dict) -> dict:
    dom, met, kind, yr = rec.get("primary"), rec.get("metric"), rec.get("kind"), rec.get("year")
    t: dict[str, int | None] = {}
    if dom in (None, "unknown"):
        t["tabularity"] = None
    else:
        t["tabularity"] = 1000 if dom == "tabular" else 500 if dom in ("recsys", "graph_bio", "time_series") else 0
    t["standard_metric"] = None if not met else (1000 if met in TABULAR_FRIENDLY else 0)
    t["playground"] = None if not kind else (1000 if kind == "Playground" else 0)
    t["recency"] = None if yr is None else (1000 if yr >= 2024 else 500 if yr >= 2022 else 0)
    return t


def score(rec: dict) -> dict:
    t = traits(rec)
    num = sum(WEIGHT[k] * v for k, v in t.items() if v is not None)
    den = sum(WEIGHT[k] for k, v in t.items() if v is not None)
    total = sum(WEIGHT.values())
    if den == 0:
        return {"score_permille": None, "band": "unknown", "traits": t, "coverage_permille": 0, "basis": "proxy"}
    s = num // den
    band = "high" if s >= 650 else "low" if s < 350 else "medium"
    return {"score_permille": s, "band": band, "traits": t, "coverage_permille": den * 1000 // total, "basis": "proxy"}


def describe() -> dict:
    return {"traits": [{"id": i, "weight": w, "reason": r, "basis": b} for i, w, r, b in TRAITS], "falsifier": FALSIFIER,
            "bands": "high >= 650, low < 350, else medium (permille of a weighted mean)",
            "warning": "A proxy built from lore and four listing traits. It orders competitions by how much they look like the ones where AutoML podiums were reported; it does not measure AutoML's success in any of them."}
