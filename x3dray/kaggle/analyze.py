"""Analysis over dataset.json: records, writeup-slug techniques, declared looks with graded robustness, value map, claims.

Rules shared with the git lane (x3dray/looks.py): the family of looks is declared before the data is read, its size m is fixed, a
look that cannot run enters the false-discovery correction with p = 1 and says why, effect sizes are Cliff's delta, p is an add-one
label-permutation count from a seeded SplitMix64 stream, q is Benjamini-Hochberg over m, and a grade is a robustness check over
declared variations, never a probability. Every number is exact integer / Fraction arithmetic; no wall clock.
"""
from __future__ import annotations

import hashlib
import json
import re
from fractions import Fraction

from .. import stats
from . import codex, exposure, insights, tagger, triage

M_PERM = 2000
MIN_SIDE = 15
EFFECT_FLOOR_PERMILLE = 100        # |Cliff delta| below 0.10 is no effect worth grading
P_ALPHA = Fraction(1, 20)
Q_SUSPECT = Fraction(1, 10)

# ---- declared family (changing it changes MANIFEST_SHA) --------------------------------------------------------------
# (id, field, group A selector, group B selector, population filter, note)
LOOKS = [
    ("kind:teams:featured-vs-playground", "teams", ("kind", "Featured"), ("kind", "Playground"), None, "crowd size"),
    ("kind:teams:featured-vs-research", "teams", ("kind", "Featured"), ("kind", "Research"), None, "crowd size"),
    ("kind:prize:featured-vs-research", "prize_usd", ("kind", "Featured"), ("kind", "Research"), None, "cash prize, dollars"),
    ("kind:solutions:featured-vs-playground", "solutions_n", ("kind", "Featured"), ("kind", "Playground"), ("done", True), "listed write-ups, finished competitions"),
    ("domain:teams:cv-vs-tabular", "teams", ("primary", "cv"), ("primary", "tabular"), ("kind", "Featured"), "crowd size inside Featured only"),
    ("domain:teams:nlp-vs-tabular", "teams", ("primary", "nlp"), ("primary", "tabular"), ("kind", "Featured"), "crowd size inside Featured only"),
    ("drift:teams:featured-later-vs-earlier", "teams", ("era", "later"), ("era", "earlier"), ("kind", "Featured"), "later half of years against the earlier half"),
    ("drift:prize:featured-later-vs-earlier", "prize_usd", ("era", "later"), ("era", "earlier"), ("kind", "Featured"), "cash prize, nominal dollars"),
]
M = len(LOOKS)
MANIFEST_SHA = hashlib.sha256(json.dumps(LOOKS, sort_keys=True).encode()).hexdigest()


def writeup_slug(link: str) -> str | None:
    m = re.search(r"/writeups/([^/?#]+)", link or "")
    return m.group(1) if m else None


def enrich(ds: dict) -> list[dict]:
    out = []
    for r in ds["competitions"]:
        cx = codex.resolve(r["metric_raw"])
        tg = tagger.tag(r, (cx or {}).get("task"))
        sols = r["solutions"]
        e = dict(r)
        e.update({
            "primary": tg["primary"], "domains": tg["domains"], "domain_confidence_permille": tg["confidence_permille"], "domain_evidence": tg["evidence"][:6],
            "metric": (cx or {}).get("key"), "metric_direction": (cx or {}).get("direction"),
            "solutions_n": None if sols is None else len(sols),
            "solution_kinds": None if sols is None else {k: sum(1 for s in sols if s["kind"] == k) for k in sorted({s["kind"] for s in sols})},
            "top3_listed": None if sols is None else sum(1 for s in sols if s["rank"] is not None and s["rank"] <= 3),
            "per_team_usd": (r["prize_usd"] // r["teams"]) if (r["prize_usd"] and r["teams"]) else None,
        })
        out.append(e)
    return out


# ---- one look ----------------------------------------------------------------------------------------------------------
def _members(rows, sel, pop, cutoffs):
    def ok(r, s):
        k, v = s
        if k == "era":
            sub = cutoffs.get(pop[1] if pop and pop[0] == "kind" else None)
            return sub is not None and r["year"] is not None and ((r["year"] > sub) if v == "later" else (r["year"] <= sub))
        return r.get(k) == v
    return [r for r in rows if (pop is None or r.get(pop[0]) == pop[1]) and ok(r, sel)]


def _delta(a: list[int], b: list[int]) -> tuple[int, int]:
    gt, lt = stats.cliff_counts(a, b)
    return gt - lt, len(a) * len(b)


def _sign(x: int) -> int:
    return (x > 0) - (x < 0)


def run_look(look, rows, cutoffs) -> dict:
    lid, field, sa, sb, pop, note = look
    A = _members(rows, sa, pop, cutoffs)
    B = _members(rows, sb, pop, cutoffs)
    xa = [(r["id"], r["year"], r[field]) for r in A if r.get(field) is not None]
    xb = [(r["id"], r["year"], r[field]) for r in B if r.get(field) is not None]
    base = {"id": lid, "field": field, "a": list(sa), "b": list(sb), "population": list(pop) if pop else None, "note": note,
            "n_a": len(xa), "n_b": len(xb), "unknown_dropped": {"a": len(A) - len(xa), "b": len(B) - len(xb)}}
    if len(xa) < MIN_SIDE or len(xb) < MIN_SIDE:
        return base | {"ran": False, "reason": f"fewer than {MIN_SIDE} known values on a side", "p": "1", "grade": "none"}
    va, vb = [x[2] for x in xa], [x[2] for x in xb]
    s_obs, denom = _delta(va, vb)
    gt_pairs, lt_pairs = stats.cliff_counts(va, vb)
    delta = s_obs * 1000 // denom if s_obs >= 0 else -((-s_obs) * 1000 // denom)
    small, large = (va, vb) if len(va) <= len(vb) else (vb, va)
    pooled = small + large
    r2 = stats.doubled_midranks(pooled)
    s_small, _ = _delta(small, large)
    rng = stats.SplitMix64(stats.seed_from(MANIFEST_SHA + lid))
    cnt = stats.perm_count_cliff(r2, len(small), abs(s_small), M_PERM, rng)
    p = Fraction(cnt + 1, M_PERM + 1)
    checks = _checks(xa, xb, s_obs)
    return base | {"ran": True, "pairs": denom, "a_higher_pairs": gt_pairs, "b_higher_pairs": lt_pairs, "delta_permille": delta, "direction": "a_higher" if delta > 0 else "b_higher" if delta < 0 else "none",
                   "median_a": stats.lower_median(sorted(va)), "median_b": stats.lower_median(sorted(vb)),
                   "perm_count": cnt, "perms": M_PERM, "p": f"{p.numerator}/{p.denominator}", "checks": checks}


def _checks(xa, xb, s_full: int) -> dict:
    sg = _sign(s_full)
    out = {}
    years = sorted({y for _i, y, _v in xa + xb if y is not None})
    if len(years) < 3:
        out["leave_one_year_out"] = {"ok": None, "why": "fewer than 3 years"}
    else:
        bad = []
        for y in years:
            a = [v for _i, yy, v in xa if yy != y]
            b = [v for _i, yy, v in xb if yy != y]
            if a and b and _sign(_delta(a, b)[0]) != sg:
                bad.append(y)
        out["leave_one_year_out"] = {"ok": not bad, "flipped_without": bad}
    halves = []
    for par in (0, 1):
        a = [v for i, _y, v in xa if i % 2 == par]
        b = [v for i, _y, v in xb if i % 2 == par]
        halves.append(_sign(_delta(a, b)[0]) if a and b else 0)
    out["interleaved_halves"] = {"ok": all(h == sg for h in halves), "signs": halves}
    pool = sorted(v for _i, _y, v in xa + xb)
    cut = stats.nearest_rank(pool, 95, 100)
    a = [v for _i, _y, v in xa if v <= cut]
    b = [v for _i, _y, v in xb if v <= cut]
    out["trim_top_5pct"] = {"ok": bool(a and b) and _sign(_delta(a, b)[0]) == sg, "cut": cut}
    return out


def grade(res: dict, q: Fraction | None) -> tuple[str, str]:
    """A pure function, applied in this fixed order."""
    if not res["ran"]:
        return "none", res["reason"]
    if abs(res["delta_permille"]) < EFFECT_FLOOR_PERMILLE:
        return "none", "effect below the floor"
    p = Fraction(*map(int, res["p"].split("/")))
    if p > P_ALPHA:
        return "none", "permutation p above 1/20"
    if q is None or q > Q_SUSPECT:
        return "suspected", "q above 1/10"
    ck = res["checks"]
    failed = [k for k, v in ck.items() if v["ok"] is False]
    unavailable = [k for k, v in ck.items() if v["ok"] is None]
    if failed:
        return "likely", f"check failed: {', '.join(failed)}"
    if unavailable:
        return "likely", f"check unavailable: {', '.join(unavailable)}"
    if q > P_ALPHA:
        return "likely", "q above 1/20"
    return "confirmed", "all checks pass at q <= 1/20"


SAY_AT_MOST = {"none": "no claim", "suspected": "may differ", "likely": "probably differs", "confirmed": "differs, robustly across the declared checks"}


def era_cutoffs(rows) -> dict:
    out = {}
    for k in {r["kind"] for r in rows}:
        ys = sorted(r["year"] for r in rows if r["kind"] == k and r["year"] is not None)
        out[k] = stats.lower_median(ys) if ys else None
    return out


def run_looks(rows: list[dict]) -> dict:
    cut = era_cutoffs(rows)
    res = [run_look(lk, rows, cut) for lk in LOOKS]
    items = [(r["id"], Fraction(*map(int, r["p"].split("/")))) for r in res if r["ran"]]
    qs = stats.bh_q(items, M) if items else {}
    for r in res:
        q = qs.get(r["id"])
        r["q"] = None if q is None else f"{q.numerator}/{q.denominator}"
        r["grade"], r["reason"] = grade(r, q)
        r["say_at_most"] = SAY_AT_MOST[r["grade"]]
    return {"m": M, "manifest_sha256": MANIFEST_SHA, "perms": M_PERM, "era_cutoff_year": cut, "looks": res,
            "grades_are": "a robustness check over declared variations, never a probability"}


# ---- value map -----------------------------------------------------------------------------------------------------------
def value_map(rows: list[dict]) -> dict:
    """Quadrants by the medians of the plotted population (declared), not by hand-picked thresholds.
    x: teams (log), y: cash prize (log). Zero-cash competitions sit on a shelf below the lowest prize; unknown is not plotted."""
    plotted = [r for r in rows if r["teams"] and r["prize_usd"] is not None]
    cash = sorted(r["prize_usd"] for r in plotted if r["prize_usd"] > 0)
    teams = sorted(r["teams"] for r in plotted)
    med_t = stats.lower_median(teams) if teams else None
    med_p = stats.lower_median(cash) if cash else None
    quads = {}
    for r in plotted:
        hi_p = r["prize_usd"] >= med_p if med_p is not None else False
        many = r["teams"] >= med_t
        q = ("gold_rush" if many else "hidden_gem") if hi_p else ("community" if many else "niche")
        quads[str(r["id"])] = q
    counts = {}
    for q in quads.values():
        counts[q] = counts.get(q, 0) + 1
    return {"median_teams": med_t, "median_cash_prize": med_p, "quadrant": quads, "counts": dict(sorted(counts.items())),
            "plotted": len(plotted), "unplotted": {"teams_unknown": sum(1 for r in rows if not r["teams"]),
                                                    "prize_unknown": sum(1 for r in rows if r["prize_usd"] is None)},
            "zero_cash_on_shelf": sum(1 for r in plotted if r["prize_usd"] == 0),
            "definitions": {"hidden_gem": "cash prize >= median cash prize and teams < median teams",
                            "gold_rush": "cash prize >= median and teams >= median", "community": "below median cash (incl. none) and teams >= median",
                            "niche": "below median cash and teams < median"},
            "warning": "dollars per team is not expected value: prizes are paid to the top few, so a high ratio is a crowd-size signal, not a payout."}


# ---- techniques from writeup slugs (title words only) -------------------------------------------------------------------
TECH = {
    "ensemble": r"ensembl", "stacking": r"stack", "blending": r"blend", "xgboost": r"xgb|xgboost", "lightgbm": r"lgb|lightgbm", "catboost": r"catboost",
    "gbdt": r"gbdt|gbm|boost", "nn": r"(?<![a-z])nn(?![a-z])|neural", "transformer": r"transformer|bert|deberta|roberta|gpt|llm|llama|qwen|gemma",
    "cnn_backbone": r"efficientnet|resnet|convnext|resnext|densenet|nfnet|vit(?![a-z])", "segmentation": r"unet|u-net|segment", "detection": r"yolo|detr|detect",
    "pseudo_label": r"pseudo", "augmentation": r"augment|mixup|cutmix|tta", "distillation": r"distill", "finetune": r"fine-?tun|lora|qlora|sft",
    "feature_eng": r"feature|fe(?![a-z])", "validation": r"cv(?![a-z])|validation|kfold|fold", "leak": r"leak", "automl": r"autogluon|automl|h2o|lightautoml|tpot|auto-?sklearn|tabpfn",
    "agent": r"agent|vibe|copilot|claude|gemini|chatgpt|codex", "gpu_rapids": r"rapids|cudf|cuml", "simple": r"simple|baseline|small|single",
}
_TECH_RE = {k: re.compile(v) for k, v in TECH.items()}


def techniques(rows: list[dict]) -> dict:
    n = 0
    hits: dict[str, int] = {k: 0 for k in TECH}
    by_year: dict[int, dict] = {}
    for r in rows:
        for s in r["solutions"] or []:
            sl = writeup_slug(s["link"])
            if not sl:
                continue
            n += 1
            y = by_year.setdefault(r["year"], {"n": 0, "automl": 0, "agent": 0})
            y["n"] += 1
            for k, rx in _TECH_RE.items():
                if rx.search(sl.lower()):
                    hits[k] += 1
                    if k in ("automl", "agent"):
                        y[k] += 1
    return {"denominator": n, "of_solutions": sum(len(r["solutions"] or []) for r in rows),
            "counts": {k: v for k, v in sorted(hits.items(), key=lambda kv: (-kv[1], kv[0]))},
            "by_year": {str(y): by_year[y] for y in sorted(by_year, key=lambda v: (v is None, v))},
            "basis": "data", "limits": ["only /writeups/ links carry title words; discussion links are numeric ids, and the writeups format exists only for recent competitions (see by_year), so this is a recency-limited sample",
                                          "the `agent` words also match game-playing agents, not only LLM coding agents; read the titles before concluding",
                                          "title words under-count: a write-up that stacks may not say so in its title",
                                          "a lower bound, and a share of write-up titles, not of winning solutions"]}


# ---- claims ledger ---------------------------------------------------------------------------------------------------------
UNMEASURED = [
    ("C-ensemble", "Almost every gold solution is an ensemble.", "needs solution text and medals", "share of gold write-ups naming a blend/stack, with denominator"),
    ("C-pseudo", "Pseudo-labeling appears in about a third of winning solutions.", "needs solution text", "share by domain and year"),
    ("C-gbm-tabular", "Neural nets beat GBDTs in only a few tabular competitions.", "needs solution text and domain labels", "count of tabular winners by model family"),
    ("C-shakeup", "Small test sets, time splits and many teams drive leaderboard shake-up.", "needs public/private leaderboards", "rank delta of the top 100 against test size, split type and team count"),
    ("C-metric-switch", "Switching to a metric-aligned loss jumps 100+ places.", "needs solution text and leaderboards", "reported rank change among write-ups that say they switched"),
    ("C-pretrain", "Every CV/NLP winner since 2019 used pretrained weights.", "needs solution text", "share of CV/NLP winners naming pretrained backbones"),
    ("C-hyperparams", "Hyperparameter tuning is about 5% of the win.", "not testable from public data", "none: an opinion about effort, not an outcome"),
    ("C-effort-split", "The 25/20/25/15/5/10 effort split of a win.", "not testable from public data", "none: an opinion about effort, not an outcome"),
]


def claims(rows: list[dict], vm: dict, looks: dict, tech: dict) -> list[dict]:
    teams = sorted(r["teams"] for r in rows if r["teams"])
    q = lambda num, den: stats.nearest_rank(teams, num, den)
    prizes = sorted(r["prize_usd"] for r in rows if r["prize_usd"])
    g = stats.gini_ratio(prizes)
    top = stats.top_share_ratio(prizes, 10)
    by_year: dict[int, int] = {}
    for r in rows:
        if r["prize_usd"] and r["year"]:
            by_year[r["year"]] = by_year.get(r["year"], 0) + r["prize_usd"]
    ys = sorted(by_year)
    half = len(ys) // 2
    early = sum(by_year[y] for y in ys[:half])
    late = sum(by_year[y] for y in ys[half:])
    unk = sum(1 for r in rows if r["primary"] == "unknown")
    out = [
        {"id": "M-longtail", "claim": "A few competitions have thousands of teams; most have hundreds; a tail has few.", "status": "measured", "basis": "data",
         "numbers": {"n_with_teams": len(teams), "p10": q(10, 100), "p50": q(50, 100), "p90": q(90, 100), "max": teams[-1] if teams else None,
                     "share_under_100": stats.permille(sum(1 for t in teams if t < 100), len(teams)) if teams else None,
                     "share_1000_plus": stats.permille(sum(1 for t in teams if t >= 1000), len(teams)) if teams else None}, "unit": "permille where named share"},
        {"id": "M-prize-concentration", "claim": "Cash prize money is concentrated in few competitions.", "status": "measured", "basis": "data",
         "numbers": {"n_cash": len(prizes), "top_decile_share": None if top is None else f"{top[0]}/{top[1]}", "gini": None if g is None else f"{g[0]}/{g[1]}"}},
        {"id": "M-prize-growth", "claim": "Total cash prize per year grows over time (nominal dollars).", "status": "measured", "basis": "data",
         "numbers": {"years": ys, "early_half_total": early, "late_half_total": late, "by_year": {str(y): by_year[y] for y in ys}}},
        {"id": "M-hidden-gems", "claim": "There are competitions with above-median prize and below-median crowd.", "status": "measured", "basis": "data",
         "numbers": vm["counts"] | {"median_teams": vm["median_teams"], "median_cash_prize": vm["median_cash_prize"]}},
        {"id": "M-unplaced-domain", "claim": "A large share of competitions fit no domain.", "status": "measured", "basis": "data",
         "numbers": {"unplaced": unk, "of": len(rows), "permille": stats.permille(unk, len(rows))}},
        {"id": "M-techniques-from-titles", "claim": "Technique prevalence among winners.", "status": "partly measured", "basis": "data",
         "numbers": {"writeup_titles": tech["denominator"], "of_listed_solutions": tech["of_solutions"],
                     "ensemble": tech["counts"]["ensemble"], "stacking": tech["counts"]["stacking"], "automl": tech["counts"]["automl"], "agent": tech["counts"]["agent"]},
         "limits": tech["limits"]},
    ]
    for cid, text, needs, test in UNMEASURED:
        out.append({"id": cid, "claim": text, "status": "unmeasured", "basis": "lore", "needs": needs, "declared_test": test,
                    "source": "the session transcript's blueprint; its figures were illustrative, not counted"})
    return out


def analyze(ds: dict) -> dict:
    rows = enrich(ds)
    vm = value_map(rows)
    lk = run_looks(rows)
    tech = techniques(rows)
    dom: dict[str, int] = {}
    for r in rows:
        dom[r["primary"]] = dom.get(r["primary"], 0) + 1
    mix: dict[str, dict] = {}
    for r in rows:
        if r["metric"]:
            mix.setdefault(r["metric"], {}).setdefault(r["kind"], 0)
            mix[r["metric"]][r["kind"]] += 1
    unresolved: dict[str, int] = {}
    for r in rows:
        if r["metric_raw"] and not r["metric"]:
            unresolved[r["metric_raw"]] = unresolved.get(r["metric_raw"], 0) + 1
    ex = {r["id"]: exposure.score(r) for r in rows}
    tc = triage.components(rows, ex)
    for r in rows:
        r["exposure"] = ex[r["id"]]
        r["triage"] = tc[r["id"]]
    return {
        "insights": insights.analyze(rows), "exposure_model": exposure.describe(), "triage_model": triage.describe(),
        "competitions": rows, "value_map": vm, "looks": lk, "techniques": tech, "claims": claims(rows, vm, lk, tech),
        "domains": {"counts": dict(sorted(dom.items(), key=lambda kv: (-kv[1], kv[0]))), "palette": tagger.palette(), "min_score": tagger.MIN_SCORE},
        "metrics": {"resolved": sum(1 for r in rows if r["metric"]), "unresolved": dict(sorted(unresolved.items(), key=lambda kv: (-kv[1], kv[0]))[:60]),
                    "unusable": sum(1 for r in rows if not r["metric_raw"]), "by_kind": mix, "codex": codex.table()},
    }
