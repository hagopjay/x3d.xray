"""Multi-label domain tagger with evidence. Keyword rules, no model; every label names the words that earned it.

Fields read: title (weight 3), desc (2), metric (2), slug (1). A term ending in `*` matches a prefix. A domain is assigned when its
score reaches MIN_SCORE; labels within HALF of the top score are kept (multi-label). Nothing reaching MIN_SCORE is `unknown`, not
`other`: a competition we cannot place says so, and the unknown share is part of the ledger.
"""
from __future__ import annotations

import re

MIN_SCORE = 2
DOMAINS = {
    "cv": ("Computer Vision", "#338ced", [
        "image*", "photo*", "pet*", "shelter", "picture*", "pixel*", "visual*", "vision", "segmentation", "detection", "detect", "object*", "ocr",
        "x-ray*", "xray*", "retina*", "pathology", "histopatholog*", "mri", "ct", "radiolog*", "satellite*", "aerial", "face*",
        "facial", "tumor*", "cancer*", "skin", "leaf", "plant*", "whale*", "dog*", "video*", "drone*", "mask*",
        "driving", "vehicle*", "autonomous", "fashion", "keypoint*", "landmark*", "recognition", "handwrit*", "digit*", "captcha", "camera*", "scene*"]),
    "nlp": ("Natural Language", "#e76624", [
        "text", "language", "word*", "sentence*", "document*", "essay*", "nlp", "tweet*", "review*", "sentiment", "toxic*", "spam",
        "translat*", "summariz*", "question*", "answer*", "comment*", "quora", "reddit", "stack overflow", "news", "headline*",
        "reading", "writing", "token*", "bert", "llm", "prompt*", "gemma", "chatbot", "wikipedia", "argument*", "lyric*", "fake"]),
    "tabular": ("Tabular / Structured", "#00a888", [
        "default", "fraud", "churn", "credit", "loan*", "insurance", "claim*", "price*", "pricing", "customer*", "bank*", "santander",
        "tabular", "forecast*", "cost", "income", "sales", "survival", "titanic", "house", "housing",
        "regression", "classification", "risk", "purchase*", "conversion", "click*", "ads", "advertis*", "student*", "employee*"]),
    "time_series": ("Time Series", "#d28e05", [
        "time series", "forecast*", "temporal", "seasonal*", "sales", "demand", "energy", "weather", "stock*", "traffic", "sensor*",
        "electric*", "power", "load", "web traffic", "m5", "store*", "walmart", "rossmann", "favorita", "earthquake*", "trading",
        "market*", "volatility", "crypto*", "bitcoin", "g-research"]),
    "graph_bio": ("Graph / Bio / Chem", "#e24d8b", [
        "molecul*", "protein*", "gene*", "genom*", "drug*", "compound*", "binding", "bio*", "chem*", "rna", "dna", "peptide*",
        "enzyme*", "mechanism*", "graph", "network*", "node*", "link prediction", "smiles", "antibiotic*", "species", "microbio*",
        "vaccine*", "covid*", "pharma*", "neuro*", "eeg", "ecg", "heart*", "patient*", "disease*", "clinical", "medical", "lung*", "pulmonary", "hospital*", "health*"]),
    "recsys": ("Recommendation / Ranking", "#0aac23", [
        "recommend*", "suggestion*", "rating*", "preference*", "ctr", "engagement", "collaborative", "personaliz*", "relevance",
        "ranking", "search", "expedia", "hotel*", "movie*", "music", "playlist*", "netflix", "retrieval", "matching"]),
    "audio": ("Audio / Speech", "#9887ef", [
        "audio", "sound*", "speech", "voice*", "music*", "spectrogram*", "mel", "mfcc", "bird*", "whale*", "acoustic*", "speaker*",
        "song*", "birdclef", "podcast*", "noise", "call*", "sign language"]),
    "rl_games": ("RL / Games / Optimization", "#eb6263", [
        "reinforcement", "agent*", "reward*", "game*", "strategy", "chess", "poker", "halite", "hungry geese", "lux ai",
        "kore", "rock, paper", "connectx", "simulation*", "santa", "optimi*", "packing", "puzzle*", "lux", "bot", "tournament", "snake"]),
}
_FIELD_W = (("title", 3), ("desc", 2), ("metric", 2), ("slug", 1))
_CACHE: dict[str, re.Pattern] = {}


def _pat(term: str) -> re.Pattern:
    if term not in _CACHE:
        t = re.escape(term.rstrip("*")).replace(r"\ ", r"[\s\-]+")
        _CACHE[term] = re.compile(r"(?<![a-z0-9])" + t + (r"[a-z]*" if term.endswith("*") else r"(?![a-z0-9])"), re.I)
    return _CACHE[term]


def tag(rec: dict, metric_task: str | None = None) -> dict:
    fields = {"title": rec.get("title") or "", "desc": rec.get("desc") or "", "metric": rec.get("metric_raw") or "",
              "slug": (rec.get("slug") or "").replace("-", " ").replace("_", " ")}
    score: dict[str, int] = {}
    evidence: list[dict] = []
    for dom, (_name, _col, terms) in DOMAINS.items():
        for term in terms:
            p = _pat(term)
            for f, w in _FIELD_W:
                m = p.search(fields[f])
                if m:
                    score[dom] = score.get(dom, 0) + w
                    evidence.append({"domain": dom, "term": term.rstrip("*"), "field": f, "w": w})
                    break      # one hit per term, at its heaviest field
    # the metric's task is an independent, weak signal: detection/segmentation -> cv, speech/generation -> text or audio
    hints = {"detection": "cv", "segmentation": "cv", "sequence / speech": "audio", "generation": "nlp", "forecasting": "time_series",
             "hierarchical forecasting": "time_series", "probabilistic forecast": "time_series"}
    if metric_task in hints:
        d = hints[metric_task]
        score[d] = score.get(d, 0) + 2
        evidence.append({"domain": d, "term": f"metric task: {metric_task}", "field": "metric", "w": 2})
    ranked = sorted(((s, d) for d, s in score.items() if s >= MIN_SCORE), key=lambda x: (-x[0], x[1]))
    if not ranked:
        return {"domains": [], "primary": "unknown", "confidence_permille": 0, "score": score, "evidence": evidence}
    top = ranked[0][0]
    keep = [d for s, d in ranked if 2 * s >= top]
    total = sum(s for s, _ in ranked)
    return {"domains": keep, "primary": keep[0], "confidence_permille": top * 1000 // total, "score": score,
            "evidence": [e for e in evidence if e["domain"] in keep]}


def palette() -> dict:
    return {k: {"name": v[0], "color": v[1]} for k, v in DOMAINS.items()} | {"unknown": {"name": "Unplaced", "color": "#7f8c97"}}
