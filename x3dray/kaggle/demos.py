"""Worked demonstrations: small deterministic computations that make a Kaggle heuristic visible as numbers.

Every figure in a demo is computed here, at build time, from arithmetic or a seeded generator (SplitMix64 from x3dray.stats), and the
sentences that cite a figure are f-strings over the computed value, so the prose cannot drift from the number. Basis is `calc`: these
show a mechanism on toy data. They are not measurements of Kaggle, and each one says what it does not show.
"""
from __future__ import annotations

import math

from .. import stats


def _uniform(rng: "stats.SplitMix64") -> float:
    """A float in (0, 1) from the repo's seeded stream."""
    return ((rng.next_u64() >> 11) + 0.5) / float(1 << 53)


def _normal(rng) -> float:
    u1, u2 = _uniform(rng), _uniform(rng)
    return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)


def auc(scores: list[float], labels: list[int]) -> float:
    """Rank-sum AUC with midranks for ties (the probability a random positive outranks a random negative)."""
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    ranks = [0.0] * len(scores)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and scores[order[j + 1]] == scores[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2.0 + 1.0
        i = j + 1
    pos = [r for r, y in zip(ranks, labels) if y == 1]
    n1, n0 = len(pos), len(labels) - len(pos)
    return (sum(pos) - n1 * (n1 + 1) / 2.0) / (n1 * n0)


def _rank01(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    for pos, i in enumerate(order):
        r[i] = pos / (len(xs) - 1)
    return r


# ---- 1. log loss: confident mistakes are priced steeply -----------------------------------------------------------------
def logloss_cost() -> dict:
    ps = [0.99, 0.9, 0.7, 0.5, 0.3, 0.1, 0.01, 0.001]
    rows = [{"p_true_class": p, "cost": round(-math.log(p), 3)} for p in ps]
    clipped = round(-math.log(1e-7), 2)
    c01, c001 = -math.log(0.01), -math.log(0.5)
    return {
        "id": "logloss-cost", "title": "Log loss: what one confident mistake costs", "basis": "calc",
        "rows": rows,
        "reading": f"Giving the true class probability 0.001 costs {round(-math.log(0.001), 2)} nats; saying 0.5 costs {round(c001, 2)}. "
                   f"So one row at 0.01 ({round(c01, 2)}) costs as much as about {int(c01 / (-math.log(0.99)))} rows predicted at 0.99 added together. "
                   f"Without clipping a probability of exactly 0 costs infinity; clipping at 1e-7 caps one row at {clipped}.",
        "heuristic": "Under log loss, shrink extreme predictions: clip, then calibrate after blending. Being right is cheap; being confidently wrong is not.",
        "does_not_show": "How often a real model is confidently wrong: that depends on the data.",
    }


# ---- 2. AUC: only the order matters, so blend ranks, not raw scores -------------------------------------------------------
def auc_rank_blend(seed: str = "demo:auc") -> dict:
    rng = stats.SplitMix64(stats.seed_from(seed))
    n = 4000
    y = [1 if _uniform(rng) < 0.3 else 0 for _ in range(n)]
    signal = [(1.0 if yi else 0.0) + _normal(rng) for yi in y]          # a latent score both models see through noise
    a = [0.5 + 0.12 * (s + 0.9 * _normal(rng)) for s in signal]          # model A: probabilities-like scale, around 0.5
    b = [14.0 * (s + 0.9 * _normal(rng)) for s in signal]                # model B: a logit-like scale, 100x wider
    mean_blend = [(u + v) / 2.0 for u, v in zip(a, b)]
    ra, rb = _rank01(a), _rank01(b)
    rank_blend = [(u + v) / 2.0 for u, v in zip(ra, rb)]
    cube = [x ** 3 for x in a]
    r = {k: round(auc(v, y), 4) for k, v in
         {"model_a": a, "model_b": b, "mean_blend": mean_blend, "rank_blend": rank_blend, "model_a_cubed": cube}.items()}
    return {
        "id": "auc-rank-blend", "title": "AUC: blend ranks, because only order counts", "basis": "calc", "seed": seed, "n": n, "auc": r,
        "reading": f"Cubing model A's scores changes every value but not the order, so AUC stays {r['model_a_cubed']} (was {r['model_a']}). "
                   f"A plain mean of an A-like and a B-like score lets the wider-scale model dominate: the mean blend scores {r['mean_blend']}, "
                   f"almost exactly B alone ({r['model_b']}). Averaging ranks gives each model an equal vote: {r['rank_blend']}.",
        "heuristic": "For AUC / Gini / ranking metrics, convert each model's output to ranks (or z-scores) before averaging; never tune probability calibration for them.",
        "does_not_show": "That rank blending always wins: here two similar-quality models of very different scale were built to make the point.",
    }


# ---- 3. blending: why diversity matters more than model count ---------------------------------------------------------------
def blend_variance() -> dict:
    rhos = [0.0, 0.5, 0.9, 0.99]
    ns = [1, 2, 5, 10, 50]
    grid = {str(rho): {str(n): round((1 + (n - 1) * rho) / n, 3) for n in ns} for rho in rhos}
    return {
        "id": "blend-variance", "title": "Blending: the error of an average depends on how correlated the models are", "basis": "calc",
        "formula": "variance of the mean of N equally-noisy models whose errors have correlation rho: sigma^2 * (1 + (N - 1) * rho) / N",
        "grid": grid, "matrix": [[round((1 + (n - 1) * rho) / n, 3) for n in ns] for rho in rhos], "ns": ns, "rhos": rhos,
        "reading": f"Ten models whose errors are uncorrelated keep {grid['0.0']['10']} of one model's error variance. Ten models at correlation 0.9 keep "
                   f"{grid['0.9']['10']}, and fifty at 0.99 still keep {grid['0.99']['50']}: past a handful, adding near-copies buys almost nothing.",
        "heuristic": "Spend effort on models that are wrong in different places (a different family, features, seed of the split, or loss), not on the 11th variant of the same model.",
        "does_not_show": "Bias: blending averages away variance, not systematic error all models share.",
    }


# ---- 4. winner's curse: the best of many noisy scores is optimistic ----------------------------------------------------------
def winners_curse() -> dict:
    def emax(n: int) -> float:
        """E[max of n standard normals], by trapezoid integration of n * x * phi(x) * Phi(x)^(n-1)."""
        if n == 1:
            return 0.0
        lo, hi, steps = -8.0, 8.0, 16000
        h = (hi - lo) / steps
        tot = 0.0
        for i in range(steps + 1):
            x = lo + i * h
            phi = math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)
            cdf = 0.5 * (1.0 + math.erf(x / math.sqrt(2)))
            w = 0.5 if i in (0, steps) else 1.0
            tot += w * n * x * phi * cdf ** (n - 1)
        return tot * h
    ns = [1, 2, 10, 50, 150, 850]
    vals = {str(n): round(emax(n), 2) for n in ns}
    return {
        "id": "winners-curse", "title": "Winner's curse: the best of N experiments looks better than it is", "basis": "calc", "values": vals,
        "formula": "expected best of N models that are all truly equal, measured in units of the cross-validation noise (one standard error)",
        "reading": f"If 850 experiments were all truly equal, the best one would still score about {vals['850']} noise units above average on validation, "
                   f"and the best of 10 about {vals['10']}. A gain smaller than that is what luck alone produces. "
                   "This is why a long agent run or a long hyperparameter search overfits the validation set it keeps reading.",
        "heuristic": "Count how many things you tried. Require a gain larger than the expected maximum of that many noise draws, keep a holdout nobody tuned on, and choose final submissions for robustness, not for the top CV number.",
        "does_not_show": "The size of a real experiment's noise: measure it by repeating one experiment across seeds and fold splits.",
    }


# ---- 5. squared error: one outlier can dominate RMSE ----------------------------------------------------------------------------
def outlier_share(seed: str = "demo:rmse") -> dict:
    rng = stats.SplitMix64(stats.seed_from(seed))
    n = 1000
    errs = [_normal(rng) for _ in range(n)]
    base = sum(e * e for e in errs)
    out = 12.0
    share = out * out / (base + out * out)
    mae_share = out / (sum(abs(e) for e in errs) + out)
    return {
        "id": "rmse-outlier", "title": "RMSE: how much one outlier counts", "basis": "calc", "seed": seed, "n": n,
        "shares": {"squared_error": round(share, 3), "absolute_error": round(mae_share, 3)},
        "reading": f"{n} errors of typical size 1 plus one error of 12: that single row is {round(100 * share, 1)}% of the total squared error "
                   f"but {round(100 * mae_share, 1)}% of the total absolute error. RMSE listens to it; MAE barely does.",
        "heuristic": "Under RMSE, look at the largest residuals first: fix or model them, or use a robust training loss. Under MAE, blend by the median.",
        "does_not_show": "Whether the outlier is an error in the data or a real case the test set will also contain: find out before deleting it.",
    }


# ---- 6. leaderboard noise: how many places is a small gap worth? --------------------------------------------------------------
def leaderboard_noise() -> dict:
    p = 0.90
    rows = []
    for n in (500, 2000, 10000, 50000):
        se = math.sqrt(p * (1 - p) / n)
        rows.append({"rows": n, "se_accuracy": round(se, 4), "two_se": round(2 * se, 4)})
    return {
        "id": "leaderboard-noise", "title": "Leaderboard noise: when a gap is just sampling", "basis": "calc",
        "formula": "standard error of an accuracy p measured on n rows: sqrt(p * (1 - p) / n), here at p = 0.90", "rows": rows,
        "reading": f"On a {rows[0]['rows']}-row set an accuracy of 0.90 carries a standard error of {rows[0]['se_accuracy']}; at {rows[-1]['rows']} rows it is {rows[-1]['se_accuracy']}. "
                   f"A gap of 0.003 is {round(0.003 / rows[0]['se_accuracy'], 1)} standard errors at the first size and {round(0.003 / rows[-1]['se_accuracy'], 1)} at the last. The private set is a different sample of rows, "
                   "so where many teams sit inside one noise band their final order is largely luck, and that is the mechanism of a shake-up.",
        "heuristic": "Trust your cross-validation over the public score, and the more so when the public set is small, the metric is noisy, or the split is by time.",
        "does_not_show": "The real size of any shake-up (that needs public and private leaderboards, which this listing lacks). Two models scored on the same rows share much of their noise, so the noise in a gap between them is smaller than each score's error bar.",
    }


def all_demos() -> list[dict]:
    return [logloss_cost(), auc_rank_blend(), blend_variance(), winners_curse(), outlier_share(), leaderboard_noise()]
