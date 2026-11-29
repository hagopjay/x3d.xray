"""AutoML and agents: sourced evidence, and a cost model whose rates are inputs with a source and a date, never silent constants.

`basis` is `web` for what was read from the cited page on the date given (the claim is the page's, not ours), `calc` for arithmetic
over declared inputs. Price pages change: verify before spending.
"""
from __future__ import annotations

EVIDENCE = [
    {"id": "ag-2024", "claim": "AutoGluon placed top 3 in 15 of 18 tabular Kaggle competitions in 2024, 7 firsts, never outside the top 1%.",
     "who": "AutoGluon team (self-reported)", "url": "https://auto.gluon.ai/stable/whats_new/index.html", "read": "2026-11-18",
     "caveat": "self-curated list; no denominator of competitions where it was tried and did poorly"},
    {"id": "ag-2025-26", "claim": "15 listed entries in 2025-26, all top 8, 13 podiums; several Playground comps show AutoGluon in many top-17 solutions at once.",
     "who": "autogluon/AWESOME.md", "url": "https://github.com/autogluon/autogluon/blob/master/AWESOME.md", "read": "2026-11-18",
     "caveat": "a list of its wins; when many top teams use the same tool it becomes the floor, not the edge"},
    {"id": "nvidia-churn", "claim": "Playground S6E3 (telecom churn, AUC) won in March 2026 with three LLM agents under a human: 600K+ lines of code, 850 experiments, a four-level stack of 150 models.",
     "who": "NVIDIA developer blog", "url": "https://developer.nvidia.com/blog/winning-a-kaggle-competition-with-generative-ai-assisted-coding/", "read": "2026-11-18",
     "caveat": "no GPU count or dollar cost disclosed"},
    {"id": "aira3", "claim": "Meta's AIRA3 agent placed 8th of about 4,000 teams (gold) in an NVIDIA-run Nemotron reasoning competition, June 2026.",
     "who": "Meta FAIR, via secondary coverage", "url": "https://explainx.ai/blog/meta-aira3-gold-medal-nvidia-kaggle-nemotron-2026", "read": "2026-11-18",
     "caveat": "vendor claim read through reposts; check the paper before relying on it"},
    {"id": "aira2-compute", "claim": "AIRA2 used 8 GPU workers and matched the strongest MLE-bench agents at a 24 GPU-hour budget; more compute kept helping.",
     "who": "arXiv 2603.26499", "url": "https://arxiv.org/pdf/2603.26499", "read": "2026-11-18", "caveat": "benchmark of 30 competitions, not live leaderboards"},
    {"id": "tabpfn", "claim": "TabPFN-3.5 reports first place on the historical Otto competition out of the box, about a minute on one GPU; AutoGluon 1.6 reached rank 9 in under an hour.",
     "who": "Prior Labs / AutoGluon author posts", "url": "https://arxiv.org/pdf/2609.17895", "read": "2026-11-18", "caveat": "one historical competition; vendor-reported"},
    {"id": "mle-bench", "claim": "On MLE-bench, medal rates went from 16.9% (AIDE + o1-preview, 2024) to 47.7% on the 22-task Lite set (AIRA-dojo) and 36% on all 75 (CoMind).",
     "who": "OpenAI; Meta/UCL; CoMind authors", "url": "https://arxiv.org/html/2507.02554v2", "read": "2026-11-18", "caveat": "offline replays of past competitions, not live"},
    {"id": "free-compute", "claim": "Kaggle notebooks give about 30 GPU-hours a week (one P100 or two T4) with 12-hour sessions; nine 2025 winning solutions trained entirely on free notebooks.",
     "who": "aggregator pages; AWS builder article", "url": "https://builder.aws.com/content/3GPG0ESURRFojzYvMfSMLuHTRhh/how-to-compete-on-kaggle-in-the-generative-ai-era", "read": "2026-11-18",
     "caveat": "the weekly quota is shown in your own Kaggle account settings"},
    {"id": "rules", "claim": "Most code competitions run offline with strict time limits, so you generally cannot call a frontier model API at inference time.",
     "who": "AWS builder article", "url": "https://builder.aws.com/content/3GPG0ESURRFojzYvMfSMLuHTRhh/how-to-compete-on-kaggle-in-the-generative-ai-era", "read": "2026-11-18",
     "caveat": "read each competition's rules; offline foundation-model weights must be attached as a dataset"},
    {"id": "humans-edge", "claim": "Where humans keep an edge: validation design and leak-spotting, deciding which ideas deserve compute, reading the rules, final-submission risk.",
     "who": "AWS builder article", "url": "https://builder.aws.com/content/3GPG0ESURRFojzYvMfSMLuHTRhh/how-to-compete-on-kaggle-in-the-generative-ai-era", "read": "2026-11-18", "caveat": "one practitioner's view"},
]

# rate presets: (label, usd_per_gpu_hour, source, date). 0 for the free tier. Verify before use.
GPU_RATES = [
    ("Kaggle free notebook (about 30 GPU-h/week)", 0.0, "Kaggle docs via aggregators", "2026-09"),
    ("Colab compute units, T4 (about 1.19 units/h at $0.10/unit)", 0.12, "gpuperhour.com, McCormick measurement", "2026-03"),
    ("Colab Enterprise T4, Iowa", 0.42, "gpuperhour.com reading Google's price list", "2026-09-21"),
    ("RunPod community cloud B200", 5.98, "aimultiple.com", "2026"),
    ("Colab Enterprise H100, Iowa", 11.76, "gpuperhour.com reading Google's price list", "2026-09-21"),
]
LLM_PRESETS = [
    ("MLE-bench harness, one attempt, cheaper model (directional)", 5.0, "contracollective.com, authors' own harness, method not explained", "2026-08"),
    ("MLE-bench harness, one attempt, premium model (directional)", 14.0, "contracollective.com, authors' own harness, method not explained", "2026-08"),
]


def estimate(gpu_hours: float, usd_per_gpu_hour: float, llm_in_mtok: float = 0.0, llm_out_mtok: float = 0.0,
             usd_per_mtok_in: float = 0.0, usd_per_mtok_out: float = 0.0, attempts: int = 1, human_hours: float = 0.0, usd_per_human_hour: float = 0.0) -> dict:
    gpu = gpu_hours * usd_per_gpu_hour * attempts
    llm = (llm_in_mtok * usd_per_mtok_in + llm_out_mtok * usd_per_mtok_out) * attempts
    human = human_hours * usd_per_human_hour
    return {"gpu_usd": round(gpu, 2), "llm_usd": round(llm, 2), "human_usd": round(human, 2), "total_usd": round(gpu + llm + human, 2), "basis": "calc",
            "note": "attempts multiply compute and tokens, not human time; unknown inputs stay 0 and are not guesses"}
