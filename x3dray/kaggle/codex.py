"""Metric codex: raw metric names -> a normalized metric with direction, task, training loss and the one strategic trick.

Everything here is `lore` (practitioner knowledge, written down once, not measured by this tool) except `resolve`, which is
code. A metric the codex cannot place stays unresolved and is reported, never guessed.
"""
from __future__ import annotations

import re

# key: (patterns on the squashed lowercase name, direction, task, train_loss, trick)
_C = [
    ("auc", [r"^(?:weighted|meancolumnwise|columnwise|bidirectional|mean)*(?:areaunder|rocauc|auc)"], "max", "binary classification (ranking)", "BCE (focal if imbalanced)",
     "Only ranking counts: rank-average the ensemble; calibration and thresholds do not matter."),
    ("logloss", [r"logloss$", r"^logloss", r"multiclass(?:log)?loss", r"categoricalcrossentropy"], "min", "probabilistic classification", "BCE / cross-entropy",
     "Confident wrong answers cost exponentially: clip to [1e-7, 1-1e-7], calibrate after ensembling, blend by geometric mean."),
    ("rmse", [r"rootmeansquarederror$", r"^(?:weighted|mean)*rmse$", r"^(?:mean)?squarederror$", r"^mse$", r"rootmeansquareerror$"], "min", "regression", "MSE (Huber if outliers)",
     "Squared errors let outliers dominate: handle them or train with a robust loss; log-transform a right-skewed target."),
    ("rmsle", [r"logarithmicerror", r"^rmsle", r"^msle"], "min", "regression (skewed, positive)", "MSE on log1p(target)",
     "Train on log1p(target) and invert; under-prediction costs more than over-prediction."),
    ("mae", [r"meanabsoluteerror$", r"^mae$"], "min", "regression (robust)", "L1 / quantile 0.5",
     "The median is the optimal point prediction: blend by median, not mean."),
    ("gini", [r"gini"], "max", "ranking (equals 2*AUC-1)", "BCE", "Same game as AUC: only the ranking counts; rank-average."),
    ("r2", [r"^r2", r"rsquared", r"coefficientofdetermination"], "max", "regression", "MSE", "Equivalent to optimizing RMSE: the same outlier and target-transform strategy applies."),
    ("crps", [r"continuousrankprobabilityscore", r"^crps"], "min", "probabilistic forecast", "quantile / distribution loss", "Predict the whole distribution (quantiles or CDF), not a point."),
    ("accuracy", [r"accuracy"], "max", "balanced classification", "cross-entropy",
     "Only meaningful when classes are balanced; with imbalance a constant guess can score high."),
    ("f1", [r"fscore", r"^f1", r"fmeasure"], "max", "classification (threshold-dependent)", "BCE, then optimize the threshold",
     "Train on logloss, then grid-search the decision threshold on out-of-fold predictions (per class for macro)."),
    ("qwk", [r"quadraticweightedkappa", r"^qwk", r"cohenkappa"], "max", "ordinal classification", "MSE (regression), then optimized rounding",
     "Regress, then optimize the rounding thresholds on validation; never treat it as plain classification."),
    ("map_k", [r"averageprecisionatk", r"^map@", r"meanaverageprecision(?!.*detection)"], "max", "ranking / retrieval", "metric-aligned ranking loss",
     "Order matters: put the most confident predictions first; rank-average and re-rank."),
    ("map_det", [r"objectdetection", r"openimages", r"^map$", r"^ap$", r"globalap"], "max", "detection", "focal + IoU-family loss",
     "Tune NMS or use weighted boxes fusion; multi-scale test-time augmentation is nearly free."),
    ("dice_iou", [r"dice", r"jaccard", r"^iou", r"intersectionoverunion"], "max", "segmentation", "BCE + Dice",
     "Optimize the mask threshold on validation; flip/rotate TTA is almost always worth it."),
    ("smape", [r"^smape", r"symmetricmeanabsolutepercentage"], "min", "forecasting", "custom or Huber in log space",
     "Values near zero explode it: clip predictions away from zero."),
    ("mape", [r"^meanabsolutepercentageerror", r"^mape"], "min", "forecasting", "custom / log-space",
     "Under-prediction is penalized more, which biases fits upward: adjust for it."),
    ("wrmsse", [r"wrmsse", r"weightedrootmeansquaredscaled"], "min", "hierarchical forecasting", "weighted MSE",
     "Optimize for the hierarchy's weighting; the M5 solutions are the reference."),
    ("spearman", [r"spearman"], "max", "ranking", "pairwise / rank loss", "Only the ordering matters: any monotonic transform is equivalent."),
    ("mcc", [r"matthews"], "max", "binary classification", "BCE, then threshold", "Balanced under imbalance; optimize the threshold like F1."),
    ("wer_cer", [r"worderrorrate", r"^wer$", r"charactererrorrate", r"^cer$", r"levenshtein", r"editdistance"], "min", "sequence / speech", "CTC or seq2seq loss",
     "Decode with language-model rescoring; normalise text exactly as the metric does."),
    ("text_overlap", [r"^bleu", r"^rouge", r"^meteor"], "max", "generation", "cross-entropy then RL or MBR on the metric", "Optimize on the metric at decode time (MBR / reranking)."),
]
_COMPILED = [(k, [re.compile(p) for p in ps], d, t, l, tr) for k, ps, d, t, l, tr in _C]


def squash(raw: str) -> str:
    return re.sub(r"[^a-z0-9@]+", "", (raw or "").lower())


def resolve(raw: str | None) -> dict | None:
    """The codex entry for a raw metric name, or None. First match in the table's order wins; the order is the table's."""
    if not raw:
        return None
    s = squash(raw)
    for key, pats, direction, task, loss, trick in _COMPILED:
        if any(p.search(s) for p in pats):
            return {"key": key, "direction": direction, "task": task, "train_loss": loss, "trick": trick, "basis": "lore"}
    return None


def table() -> list[dict]:
    return [{"key": k, "direction": d, "task": t, "train_loss": l, "trick": tr, "basis": "lore"} for k, _p, d, t, l, tr in _C]
