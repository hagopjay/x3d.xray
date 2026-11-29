"""A seeded SYNTHETIC listing in the upstream YAML shape, for tests and demos. Nothing here is a Kaggle fact; no clock, no network."""
from __future__ import annotations

import random

KINDS = (("Featured", 5), ("Research", 3), ("Playground", 3), ("Analytics", 1), ("Recruitment", 1))
WORDS = {
    "cv": ["Image Segmentation of Satellite Photos", "Cell Detection in Pathology Images", "Plant Leaf Classification"],
    "nlp": ["Toxic Comment Classification", "Essay Scoring with Text", "Question Answer Matching"],
    "tabular": ["Credit Default Prediction", "Insurance Claim Risk", "Customer Churn"],
    "time_series": ["Store Sales Forecasting", "Energy Demand Forecast"],
    "other": ["Mystery Challenge", "Open Task"],
}
METRICS = ["Area Under Receiver Operating Characteristic Curve", "Root Mean Squared Error", "Log Loss", "Mean Absolute Error", "QuadraticWeightedKappa", "Macro F-Score", "-"]


def make_yaml(seed: int = 1, n: int = 240) -> str:
    rng = random.Random(seed)
    out = ["competitions:"]
    for i in range(n, 0, -1):
        kind = rng.choices([k for k, _ in KINDS], [w for _, w in KINDS])[0]
        year = 2010 + (n - i) * 16 // n
        dom = rng.choice(list(WORDS))
        title = f"{rng.choice(WORDS[dom])} {i}"
        crowd = {"Featured": 900, "Research": 250, "Playground": 900, "Analytics": 0, "Recruitment": 400}[kind]
        teams = 0 if crowd == 0 else max(5, int(rng.lognormvariate(0, 0.9) * crowd * (1 + (year - 2010) * 0.05 if kind == "Featured" else 1)))
        prize = {"Featured": rng.choice(["$25,000", "$50,000", "$10,000", "$100,000"]), "Research": rng.choice(["Knowledge", "$5,000", "$20,000"]),
                 "Playground": rng.choice(["Swag", "Knowledge", "Kudos"]), "Analytics": "$150,000", "Recruitment": "Jobs"}[kind]
        done = i < n - 5
        sols = [(r, f"https://www.kaggle.com/c/syn-{i}/discussion/{rng.randint(1000, 9999)}") for r in sorted(rng.sample(range(1, 12), rng.randint(0, 6)))] if done else []
        out += [f'  - number: "{i}"', f'    title: "{title}"', f'    desc: "SYNTHETIC {WORDS[dom][0]}"', f'    kind: "{kind}"', f'    prize: "{prize}"',
                f'    team: "{teams:,}"', f'    metric: "{rng.choice(METRICS)}"', f'    link: "https://www.kaggle.com/c/syn-{i}"', f'    image: "/logos/{i}.webp"',
                f'    year: "{year}"', '    isHot: "false"', f'    done: "{str(done).lower()}"', "    solutions:"]
        for r, link in sols:
            out += [f'      - rank: "{r}"', f'        link: "{link}"', '        kind: "description"']
        if not sols:
            out += ['      - rank: ""']
    return "\n".join(out) + "\n"
