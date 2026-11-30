"""Per-competition advice from the codex and a few traits. Every line is `lore`: practitioner knowledge, not measured here."""
from __future__ import annotations


def advise(rec: dict) -> list[str]:
    out: list[str] = []
    dom, met = rec.get("primary"), rec.get("metric")
    from . import codex
    cx = next((c for c in codex.table() if c["key"] == met), None) if met else None
    if cx:
        out.append(f"Metric ({cx['key']}): {cx['trick']} Train with: {cx['train_loss']}.")
    else:
        out.append("Metric not placed in the codex: read the evaluation page first and write down what it rewards and punishes.")
    if dom == "time_series":
        out.append("Validate forward in time (purged walk-forward); never let future rows into a training fold.")
    elif dom in ("cv", "nlp", "audio"):
        out.append("Start from a pretrained backbone; validate with stratified or grouped folds; plan test-time augmentation and a multi-seed blend.")
    elif dom in ("tabular", "recsys", "graph_bio"):
        out.append("Run adversarial validation (train vs test) on day one; group the folds by any entity that repeats.")
    elif dom == "rl_games":
        out.append("Build a local evaluation harness that replays opponents before spending compute on search.")
    else:
        out.append("Domain not placed: check data modality before choosing a validation scheme.")
    if rec.get("kind") == "Playground":
        out.append("Playground: a tabular baseline plus an automated stack is the common floor; the gap is validation, features and diversity.")
    if rec.get("kind") in ("Featured", "Research") and (rec.get("teams") or 0) >= 1000:
        out.append("Crowded: expect shake-up; select final submissions on cross-validation, not the public score.")
    if rec.get("solutions_n"):
        out.append(f"{rec['solutions_n']} write-ups are listed: read the validation section and what did not work before copying any model.")
    return out
