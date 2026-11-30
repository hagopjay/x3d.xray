"""The field guide: the concepts, techniques and heuristics behind the numbers, each with its mechanism, its failure mode and a check.

Everything here is `lore` (practitioner knowledge written down once) unless an entry says `calc` (it embeds a computed demo from demos.py)
or `tool` (it explains what this tool computes). Nothing here is a measurement of Kaggle. An entry earns its place by answering four
questions a reader can act on: what is it, why does it work (the mechanism), when does it fail, and how would you know.
"""
from __future__ import annotations

from . import codex, demos

SECTIONS = [
    ("read", "Reading a competition", "Before any model: what the task rewards."),
    ("metric", "Metrics", "The metric is the game. Each one implies a strategy."),
    ("valid", "Validation and leakage", "Most lost places are lost here, not in the model."),
    ("model", "Features, models and blending", "What to build, and why averaging works."),
    ("luck", "Selection, noise and luck", "How a number that looks like skill is made of chance."),
    ("auto", "AutoML and agents", "What changed, what it does to the edge, and how to use it."),
    ("tool", "Reading this tool", "What each statistic here means and what it does not."),
]

# key -> (what it rewards, what it punishes, the usual pitfall, how to check)
METRIC_WHY = {
    "auc": ("getting the order of positives above negatives right", "nothing about calibration: scale and threshold are invisible", "tuning probabilities when only the ranking is scored", "compute AUC before and after a monotone transform; it must not move"),
    "logloss": ("honest, calibrated probabilities", "confident wrong answers, steeply", "an overconfident final model or a missing clip", "plot a reliability curve on out-of-fold predictions"),
    "rmse": ("being close on the biggest values and avoiding big misses", "large errors quadratically, so outliers dominate", "ignoring a few extreme rows that carry much of the score", "list the 20 largest residuals and see what share of squared error they hold"),
    "rmsle": ("relative accuracy on a positive, skewed target", "under-prediction more than over-prediction", "forgetting to train in log space", "check that the target has no negatives before log1p"),
    "mae": ("the typical error, ignoring outliers", "nothing extra for large misses", "using a mean-based blend for a median-optimal metric", "compare mean blend and median blend on out-of-fold data"),
    "gini": ("the same thing as AUC: ordering", "nothing about calibration", "treating it as a different problem from AUC", "gini = 2 * AUC - 1; confirm with your own AUC"),
    "r2": ("the share of variance explained, relative to predicting the mean", "the same as RMSE: large errors", "comparing it across datasets with different variance", "report RMSE alongside"),
    "crps": ("a well-shaped whole distribution", "overconfident or overly wide predictive spreads", "predicting only a point", "check coverage: 80% intervals should hold about 80% of outcomes"),
    "accuracy": ("the majority class when classes are unbalanced", "nothing about rare classes", "a high score from guessing the common class", "compare against the constant-majority baseline"),
    "f1": ("balancing precision and recall on one threshold", "a badly chosen threshold", "using 0.5 by default", "grid-search the threshold on out-of-fold predictions"),
    "qwk": ("predictions close to the true ordinal level", "far-off ordinal mistakes quadratically", "training as plain classification", "regress, then fit the rounding cut points on validation"),
    "map_k": ("putting the right items near the top of a short list", "a correct item ranked low", "optimizing a loss unrelated to order", "inspect the rank position distribution of true items"),
    "map_det": ("boxes that overlap truth at stated IoU levels", "duplicates and low-overlap boxes", "leaving the NMS threshold at its default", "sweep NMS or weighted-box-fusion settings on validation"),
    "dice_iou": ("overlap between predicted and true masks", "small objects, which a few wrong pixels sink", "a fixed 0.5 mask threshold", "sweep the threshold and the minimum object size"),
    "smape": ("percentage accuracy, symmetric in over and under", "tiny actuals, whose denominators explode", "predicting near zero for sparse series", "look at the series with the smallest values first"),
    "mape": ("percentage accuracy", "under-prediction harder than over", "series that touch zero", "check for zeros in the actuals"),
    "wrmsse": ("accuracy on the high-revenue series, scaled by each series' own volatility", "errors on heavy-weight series", "equal effort on all series", "inspect the weights: a few series carry most of the score"),
    "spearman": ("the rank order of the predictions", "nothing about scale", "optimizing MSE when only order is scored", "compare after a monotone transform"),
    "mcc": ("all four confusion cells at once, robust to imbalance", "a threshold that favours one class", "using 0.5 by default", "optimize the threshold on out-of-fold predictions"),
    "wer_cer": ("exact text match after the metric's own normalization", "any edit, including formatting", "normalizing text differently from the scorer", "run the official normalization on your own predictions"),
    "text_overlap": ("overlap with reference text", "valid wording that differs from the reference", "optimizing likelihood instead of the metric", "rerank candidate outputs with the metric on validation"),
}

PROCEDURES = [
    {"id": "first-48h", "title": "The first 48 hours", "basis": "lore", "steps": [
        {"do": "Read the evaluation page and write one sentence: what does this metric reward and punish?", "why": "Every later choice (loss, blend, threshold) follows from it.", "check": "Someone else can read your sentence and predict what a good submission looks like."},
        {"do": "Build the dumbest valid baseline and submit it.", "why": "It proves the pipeline, the submission format and your clock before any effort is spent.", "check": "The public score is on the leaderboard, and it matches your local score on that data."},
        {"do": "Run adversarial validation: train a classifier to tell train rows from test rows.", "why": "If it can, test differs from train and a random split will lie to you.", "check": "Its AUC is near 0.5 (similar) or clearly above (shifted); the features it leans on are the shift."},
        {"do": "Choose the split that mimics how the test was cut: grouped, stratified or forward in time.", "why": "A validation split is a forecast of the private score; the wrong split forecasts the wrong thing.", "check": "Across folds your score is stable, and across a public submission its sign of change agrees with local change."},
        {"do": "Repeat one experiment across seeds and fold splits and write down the spread.", "why": "That spread is the smallest gain you can believe.", "check": "You can state one number: the gain below which you ignore an experiment."},
        {"do": "Run an AutoML baseline for a fixed small budget.", "why": "It sets the floor so effort goes where it beats the floor.", "check": "You know your best manual model's margin over the AutoML run."},
    ]},
    {"id": "mid-game", "title": "The middle weeks", "basis": "lore", "steps": [
        {"do": "Keep an experiment log: change, local score, public score, seed spread.", "why": "Counting what you tried is how you price the winner's curse.", "check": "You can say how many experiments produced your current best."},
        {"do": "Prefer ideas that change what the model sees (data, features, targets) over ones that change how long it trains.", "why": "Diverse errors blend; near-copies do not.", "check": "Correlation of out-of-fold errors with your best model is low."},
        {"do": "Read the discussion forum for leaks and data quirks, then verify them yourself.", "why": "Many large jumps are found by looking, not modelling.", "check": "You can state the leak or quirk in one sentence and measure its effect."},
        {"do": "Save every model's out-of-fold and test predictions.", "why": "A blend is only possible if you kept the pieces.", "check": "You can rebuild any past blend without retraining."},
    ]},
    {"id": "final-week", "title": "The final week and the choice of submissions", "basis": "lore", "steps": [
        {"do": "Blend with weights fitted on out-of-fold predictions, not on the public score.", "why": "Fitting to the public set trains on its noise.", "check": "Blend weights barely change if you refit on a different fold split."},
        {"do": "Pick one submission by cross-validation and one by robustness (a simpler blend or a different split).", "why": "Hedging between two different bets is cheap insurance against a shake-up.", "check": "The two submissions differ in method, not just seed."},
        {"do": "Do not chase the last public-score digit.", "why": "A gap inside the public noise band is a coin flip.", "check": "Compare the gap to the public set's standard error."},
    ]},
    {"id": "post-mortem", "title": "After the deadline", "basis": "lore", "steps": [
        {"do": "Read the top write-ups and extract: the validation scheme, the one thing that moved the score, and what did not work.", "why": "Winners' failures are the part nobody else writes down.", "check": "You can name each winner's validation scheme."},
        {"do": "Write your own: what you believed, what you tested and what the private score said.", "why": "The gap between belief and result is the lesson.", "check": "It names at least one belief you now hold less strongly."},
    ]},
]


def _fund(id_, sec, title, one, mech, do, fail, check, basis="lore", demo=None, see=None):
    return {"id": id_, "section": sec, "title": title, "one_line": one, "mechanism": mech, "do": do, "fails_when": fail, "check": check,
            "basis": basis, "demo": demo, "see": see or []}


def entries() -> list[dict]:
    E = [
        _fund("metric-is-game", "read", "The metric is the game", "Learn what the score rewards and punishes before touching data.",
              "A model is trained on one loss and scored on another. The distance between them is where strategy lives: thresholds, rounding, blending rules, clipping.",
              ["Write the metric's reward and punishment in one sentence.", "Train on the closest loss, then correct for the gap at prediction time."],
              "the metric is custom or undocumented; then reproduce it locally on a toy case first.", "A hand-computed score on five rows matches the evaluator's.", see=["metric-table"]),
        _fund("crowd-room", "read", "Crowd size is room, not quality", "Fewer teams means less competition for a place, not a better contest.",
              "Medals scale with the field's size, and a small field has fewer strong teams to beat. But a small field can also mean a hard, odd or unrewarding task.",
              ["Use team count as a rough measure of competition per place, alongside prize and fit."],
              "the small field is small because the data is unusable or the metric is broken.", "Read the discussion tab: are people stuck, or just few?"),
        _fund("prize-is-signal", "read", "Prize per team is not an expected payout", "A high prize per team signals a thin crowd, not money you will receive.",
              "Prizes are paid to the top few, so the expected value for a typical entrant is close to zero and dominated by the tail. Dollars per team measures how thin the crowd is, which this tool's value map uses.",
              ["Treat cash as a measure of how much strong competition a prize will draw."], "you are already near the top, where the prize is real.",
              "Compare the prize's top-3 share with the number of teams that could plausibly place."),
        _fund("shift-first", "valid", "Adversarial validation", "Train a classifier to tell train from test; the answer tells you whether random validation is safe.",
              "If a classifier can separate the two sets, the test set has a different distribution. A random split then rewards the wrong things, and the features the classifier uses show where the shift is.",
              ["Label train 0 and test 1, fit a quick model, and read its AUC and top features.", "Drop or rebuild the features that betray the split, or weight validation rows by similarity to test."],
              "the shift is in the labels, which this check cannot see.", "AUC close to 0.5 means the sets look alike; far above 0.5 names a problem and where."),
        _fund("split-like-test", "valid", "Validate the way the test was cut", "Grouped, stratified or forward-in-time: copy the mechanism that made the test set.",
              "Validation estimates the private score only if it is a miniature of the same cut. A random split of time-ordered or grouped data lets neighbours of a row sit in both train and validation, which inflates the score.",
              ["Group by any entity that repeats (user, patient, store, image source).", "For time, train on the past and validate on the future, with a gap if the target looks ahead."],
              "the test is a random sample after all, when a plain stratified split is right.", "A public-score change agrees in sign with your local change on most submissions."),
        _fund("leakage", "valid", "Leakage", "Information in training that will not exist at prediction time, or that reveals the test.",
              "A feature that encodes the answer (an ID ordering, a file timestamp, a future-looking aggregate) makes validation look great and fail privately. Some leaks are exploited in the open, and some are removed by the organizers.",
              ["Check each feature: would I have this value at prediction time?", "Fit scalers and encoders inside each fold, not before the split."],
              "the leak is real in the test set and everyone uses it; then the question is whether you are allowed and whether it survives the private split.",
              "Out-of-fold score collapses when you drop the suspect feature."),
        _fund("seed-spread", "valid", "Know your noise before you chase a gain", "Repeat one experiment with different seeds and splits and write down the spread.",
              "Cross-validation scores wobble with the seed and the folds. A gain smaller than that wobble is not evidence.",
              ["Measure the standard deviation across five repeats of the baseline.", "Ignore changes smaller than about two of those deviations."],
              "repeats are too costly; then repeat only the cheap proxy.", "The spread is written in your log before the first experiment."),
        _fund("diversity", "model", "Diversity beats count", "Blend models that make different mistakes.",
              "The average of models has less variance than a single model, but the saving depends on how correlated their errors are. Near-copies move together and average to the same answer.",
              ["Vary the family (trees, nets, linear), the features, the loss and the split seeds.", "Measure correlation of out-of-fold errors before adding a model."],
              "all models share a bias, which averaging cannot remove.", "Adding a model changes the blend's out-of-fold score by more than the seed spread.", basis="calc", demo="blend-variance"),
        _fund("rank-blend", "model", "Blend ranks for ranking metrics", "AUC, Gini and Spearman see only order, so average ranks.",
              "Models output on different scales. A plain mean lets the widest-scale model dominate, which throws away the others' votes. Ranks put every model on one scale and keep the order.",
              ["Convert each model's predictions to ranks or z-scores, then average."], "the metric is calibration-sensitive such as log loss; then average probabilities or logits.",
              "A monotone transform of one model leaves your blend's score unchanged.", basis="calc", demo="auc-rank-blend"),
        _fund("clip-calibrate", "model", "Clip and calibrate under log loss", "Never let a probability reach 0 or 1; calibrate after blending.",
              "Log loss charges the negative log of the probability given to the true class, so a confident miss is expensive and an exact 0 is infinite.",
              ["Clip to a small epsilon; blend in logit or geometric-mean space; fit a calibrator on out-of-fold data."],
              "classes are rare and clipping hides signal; then tune the epsilon on validation.", "A reliability curve of out-of-fold predictions sits near the diagonal.", basis="calc", demo="logloss-cost"),
        _fund("outliers-rmse", "model", "Outliers and squared error", "Under RMSE a few extreme rows can decide the score.",
              "Squaring makes a miss of 12 count 144 times as much as a miss of 1. A handful of extreme rows can hold a large share of the total.",
              ["Examine the largest residuals first.", "Transform skewed targets, or train a robust loss such as Huber, then check the metric."],
              "the outliers are real and will be in the test set: then model them, do not delete them.", "The 20 largest residuals' share of total squared error is small, or understood.", basis="calc", demo="rmse-outlier"),
        _fund("winners-curse", "luck", "The winner's curse", "The best of many tries is optimistic by construction.",
              "Each experiment's score is its true quality plus noise. Picking the maximum picks the luckiest, so its validation score overstates it, and the overstatement grows with the number of tries.",
              ["Log the number of tries.", "Demand a gain larger than the expected maximum of that many noise draws.", "Keep a final holdout nobody tuned on."],
              "experiments are few and strongly different, where the maximum is mostly real.", "The score on a fresh holdout is lower than the selected CV score, by roughly the predicted optimism.", basis="calc", demo="winners-curse"),
        _fund("shakeup", "luck", "Shake-up and the public board", "The public score is a noisy small sample; the private score is another.",
              "Both boards are scored on different rows. If many teams sit inside one noise band, the final order inside it is close to random.",
              ["Trust cross-validation over the public board when the public set is small or the split is by time.", "Select two final submissions that differ in method."],
              "the public and private rows are large and drawn alike, so the boards agree.", "Compare a gap to the public set's standard error before reading it as skill.", basis="calc", demo="leaderboard-noise"),
        _fund("automl-floor", "auto", "AutoML as the floor", "In tabular Playground, a tuned automated stack is now the starting line.",
              "Libraries such as AutoGluon bag and stack many model families and tune them under a time budget, and tabular foundation models need no training. When many teams run them, their result is the common baseline, and winning means beating it.",
              ["Run it first, for a fixed budget, and record its out-of-fold predictions.", "Put your effort into validation design, new features, external data and models it does not contain, then blend with it."],
              "the data is not tabular, the metric is custom, or the competition is offline with no preinstalled library.",
              "You can state your margin over the AutoML baseline in the competition's own metric."),
        _fund("agent-search", "auto", "Agents as a wider search", "An agent turns a human idea into hundreds of experiments.",
              "Coding agents write, run and compare many experiments. They multiply the number of tries, which finds more real gains and also makes the winner's curse worse.",
              ["Give agents a held-out check they cannot see.", "Let them widen the queue; keep the choice of final submission with a human."],
              "the competition runs offline with no external model at inference, or compute is the bottleneck.", "The agent's best experiment still wins on a holdout it never touched."),
        _fund("cost-ladder", "auto", "Cost is mostly compute and your time", "Free tiers go surprisingly far.",
              "Free notebooks give tens of GPU-hours a week, and a fixed-budget AutoML baseline costs minutes. Spending rises with search breadth and model size, not with ideas.",
              ["Set the budget before starting: GPU-hours, tokens and your own hours.", "Use the calculator on this tool's AutoML tab with your own rates."],
              "a new, larger model class is the only route; then costs jump by orders of magnitude.", "Your spending log matches the budget you wrote down."),
        _fund("cliff", "tool", "Cliff's delta", "The chance a random item from A beats one from B, minus the reverse.",
              "Take every pair (one from A, one from B). Count pairs where A is higher and where B is higher. Delta = (A-higher minus B-higher) divided by all pairs, from -1 to +1. It ignores outliers and needs no distribution assumption.",
              ["Read it as a size: the permille shown is delta times 1000."], "ties dominate (then delta shrinks toward 0 honestly).", "Recompute it by hand on a five-by-five example.", basis="tool"),
        _fund("perm-p", "tool", "The permutation p-value", "How often does shuffling the labels give an effect this large?",
              "Pool both groups, reshuffle which items count as A, and recompute the effect many times. p is the share of shuffles at least as large as the real one, with one added to numerator and denominator so p is never 0.",
              ["Read small p as: this effect is hard to produce by chance in this data."], "the items are not exchangeable, for example repeats of one competition series.", "The seed is fixed, so a rerun gives the same p.", basis="tool"),
        _fund("bh-q", "tool", "Benjamini-Hochberg q", "Correcting for having asked several questions.",
              "Eight looks at the same data will, by chance, throw up some small p-values. BH ranks the p-values and scales each by how many looks there are, so q is the expected share of false alarms among the looks you call.",
              ["Read q, not p, when more than one look was run."], "looks are strongly dependent, where BH remains valid under mild positive dependence but is still no guarantee.", "q is never below its p.", basis="tool"),
        _fund("grade", "tool", "What a grade means", "none, suspected, likely, confirmed: a robustness check, not a probability.",
              "A look is re-run with small, declared changes (drop a year, split in interleaved halves, trim the top 5%). A grade says how many of those the finding survives. It does not say how likely the finding is to be true.",
              ["Quote a finding at most as strongly as its grade allows."], "the data is not a sample of anything: this listing is the whole population of listed competitions, so p-values describe stability against relabelling, not sampling.", "The grade function is a pure function of the numbers shown.", basis="tool"),
    ]
    return E


def metric_table() -> list[dict]:
    out = []
    for c in codex.table():
        why = METRIC_WHY.get(c["key"])
        d = dict(c)
        if why:
            d.update({"rewards": why[0], "punishes": why[1], "pitfall": why[2], "check": why[3]})
        out.append(d)
    return out


def build() -> dict:
    ds = {d["id"]: d for d in demos.all_demos()}
    es = entries()
    for e in es:
        if e["demo"]:
            assert e["demo"] in ds, e["demo"]
    return {"sections": [{"id": a, "title": b, "blurb": c} for a, b, c in SECTIONS], "entries": es, "demos": ds,
            "metrics": metric_table(), "procedures": PROCEDURES,
            "basis_note": "lore = practitioner knowledge written down once; calc = computed demo on toy data; tool = explains what this tool computes. None is a measurement of Kaggle."}
