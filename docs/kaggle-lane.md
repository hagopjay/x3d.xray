# The Kaggle lane

What it is: evidence-linked intelligence about Kaggle competitions, built on the x3d.xray rules. It reads the kaggle-solutions listing and writes an analysis, an X3D value-map world and a dashboard.

## Run it

```sh
python3 -m x3dray kaggle all --input competitions.yml --data data/kaggle --out out/kaggle
```

Steps: `fixture` (seeded SYNTHETIC listing for tests and demos), `ingest` (listing to `kaggle.dataset.json` with a ledger), `analyze` (tags, codex, looks, value map, claims to `kaggle.analysis.json`), `build` (`index.html`, `kaggle.x3d`, `kaggle.layout.json`, `world.html`), `all`.
No dependency beyond the standard library; the dashboard needs no network; `world.html` loads X_ITE from `--xite DIR` or a pinned CDN copy.

## Input

`data/competitions.yml` upstream (MIT), or an exported CSV with the same columns: `number,title,desc,kind,prize,team,metric,link,image,year,isHot,done,solutions`. Solutions are links (kind, rank), never write-up text. The reader is a small YAML-shape parser, checked against PyYAML on all 724 rows of the 2026.11.5 listing.

## Rules

- **Unknown is not zero.** `team` 0 or unreadable, a prize that is not a dollar amount, a metric of `-`, and the write-ups of an unfinished competition are unknown. Non-cash prizes (Swag, Knowledge, Kudos, Jobs) are known zero cash and typed; other currencies are typed and not converted. A swapped prize/team row is repaired and logged. Every repair, drop and problem is a ledger line.
- **Unplaced is not "other".** The tagger is keyword rules with a minimum score; each label names the words (and field) that earned it; labels are multi-label; nothing earning a label is `unknown`.
- **Declared looks.** `analyze.LOOKS` is a family of 8 declared before the data is read (manifest hash stored). Effect: Cliff's delta. p: add-one label permutation, seeded SplitMix64. q: Benjamini-Hochberg over all 8; a look that cannot run counts with p = 1. Checks: leave-one-year-out, interleaved halves, trim top 5%. `analyze.grade` is a pure function: none / suspected / likely / confirmed. A grade is a robustness check over declared variations, never a probability.
- **Who is speaking.** `data` (counted by code), `lore` (practitioner knowledge in the codex and playbook, not measured here), `web` (what a cited page said on the date read, with its caveat), `calc` (arithmetic over declared inputs).
- **Claims ledger.** The blueprint that started this lane contained statistics that were illustrative, not counted ("87% of winners ensemble"). They are listed as `unmeasured` with the data and test that would settle them. Six claims are measured now.

## What the 2026.11.5 listing says (data, not lore)

Counted over 724 competitions (2010 to 2026); every figure is reproducible from the command above.

- Crowd size is a long tail: median 935 teams, p10 96, p90 3,314, max 10,148 (684 with a known count).
- Featured against Research: more teams (delta +0.37), higher cash prize (+0.48), all checks pass: **confirmed**. Featured later half against earlier half: more teams (+0.40) and higher prizes (+0.52): **confirmed**. Featured against Playground: crowd sizes do not differ by a graded margin (delta +0.10, below the floor); Featured has more listed write-ups (+0.48): confirmed.
- Domain crowd looks (CV or NLP against tabular, inside Featured) show no graded difference.
- Value map, medians 939 teams and $30,000: 52 hidden gems (high prize, small crowd), 177 gold rush, 162 community, 284 niche. Dollars per team is a crowd-size signal, not an expected payout.
- 164 of 724 (23%) competitions are unplaced by the tagger (the previous dashboard reported 51% as "Other").
- Write-up titles carry technique words only for 2025 and 2026: of 624 titled write-ups, 26 name an ensemble, 18 stacking, 4 AutoML. A recency-limited floor.

## Not yet (see the claims ledger)

Write-up text (needs the Kaggle API from a machine that can reach kaggle.com; the build sandbox cannot), medals and leaderboards (shake-up), Meta Kaggle enrichment (dates, direction, daily submissions, code-only flag), a *measured* AutoML-exposure signal (the proxy below is only a prior), the time-machine simulator.

## Explaining the numbers (added in 0.2.0)

The dashboard now teaches as well as counts. Each piece says what basis it stands on: `data` (counted), `calc` (computed on toy data), `proxy` (a declared guess), `lore` (practitioner knowledge, not measured), `tool` (explains what this tool computes).

- **Field guide** (`guide.py`, `demos.py`): 20 entries, each with *why it works*, *do*, *fails when* and *how you would know*; a metric table giving, for 21 metrics, what each rewards, punishes, tempts you into and how to check; and four checklists (first 48 hours, middle weeks, final week, after the deadline). Six entries embed a worked demonstration computed at build time from arithmetic or a seeded generator: log-loss cost, AUC under a monotone transform and rank blending, blend variance against error correlation, the winner's curse (expected best of N equal models, by integration), one outlier's share of squared error, and leaderboard noise. Prose that cites a number is an f-string over the computed value, and each demo states what it does not show.
- **Worked look** (Declared looks tab): one real look shown step by step: the groups, every pair compared, the permutation count, the Benjamini-Hochberg q, the stress checks and the grade.
- **Triage** (`triage.py`): seven components in 0..1000 or unknown (room, prize pull, learning material, edge over the AutoML floor, light on compute, recent, metric understood) combined by *your* weights as a mean over the known components, with the share of readable weight shown and a floor on it by default, because leaving unknowns out of a mean flatters rows with little data. The dashboard's score is pinned to the Python reference (`experiments/dump_triage_ref.py` and the DOM test).
- **AutoML-floor exposure** (`exposure.py`): a weighted mean of four listing traits (tabular domain, standard tabular metric, Playground, 2024 onward). It is a proxy: by construction it mostly separates Playground from the rest (110 of 165 Playground competitions land in the high band, 7 of 315 Featured), so it is a prior, not evidence. The test that would settle it is written beside it: the share of top-10 public notebooks importing an AutoML library, from Meta Kaggle, against the proxy.
- **Trends** (`insights.py`): counts and shares by year and by declared era, no causes claimed. In this listing Playground grew from 5.3% of listings (2010-2014) to 30.8% (2023+); among placed competitions tabular rose from 16.8% to 28.9% between 2019-2022 and 2023+ while computer vision fell from 38.4% to 21.7%; the ten largest cash prizes hold 37.1% of all cash.
- **Colour.** The domain palette is the validated reference dark palette (adjacent-pair colour-blind separation and contrast pass). Eight categories exceed what colour alone can carry in a scatter, so the map says so and the domain filter and hover carry identity.
