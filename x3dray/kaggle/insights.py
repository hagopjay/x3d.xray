"""Descriptive trends over the listing: how the mix of competitions changed. Counts and shares only, no inference, no causes.

Eras are declared here, not chosen from the data: the sentences below are built from the computed numbers, so they cannot say more than
the counts do. A share is taken over the competitions whose domain the tagger could place; the unplaced count is reported beside it.
"""
from __future__ import annotations

from .. import stats

ERAS = [("2010-2014", 2010, 2014), ("2015-2018", 2015, 2018), ("2019-2022", 2019, 2022), ("2023+", 2023, 9999)]
KINDS = ["Featured", "Research", "Playground"]          # all other kinds are folded into "Other"


def _era(year):
    for name, lo, hi in ERAS:
        if year is not None and lo <= year <= hi:
            return name
    return None


def analyze(rows: list[dict]) -> dict:
    years = sorted({r["year"] for r in rows if r["year"] is not None})
    by_year = []
    for y in years:
        rs = [r for r in rows if r["year"] == y]
        kinds = {k: sum(1 for r in rs if r["kind"] == k) for k in KINDS}
        kinds["Other"] = len(rs) - sum(kinds.values())
        teams = sorted(r["teams"] for r in rs if r["teams"])
        cash = [r["prize_usd"] for r in rs if r["prize_usd"]]
        by_year.append({"year": y, "n": len(rs), "kinds": kinds, "median_teams": stats.lower_median(teams) if len(teams) >= 3 else None,
                        "teams_known": len(teams), "cash_total": sum(cash), "cash_n": len(cash)})
    eras = []
    for name, lo, hi in ERAS:
        rs = [r for r in rows if r["year"] is not None and lo <= r["year"] <= hi]
        placed = [r for r in rs if r["primary"] != "unknown"]
        dom: dict[str, int] = {}
        for r in placed:
            dom[r["primary"]] = dom.get(r["primary"], 0) + 1
        kind = {k: sum(1 for r in rs if r["kind"] == k) for k in KINDS}
        feat_teams = sorted(r["teams"] for r in rs if r["kind"] == "Featured" and r["teams"])
        eras.append({"era": name, "n": len(rs), "placed": len(placed), "unplaced": len(rs) - len(placed),
                     "domain_counts": dict(sorted(dom.items())),
                     "domain_share_permille": {k: stats.permille(v, len(placed)) for k, v in sorted(dom.items())} if placed else {},
                     "kind_counts": kind, "kind_share_permille": {k: stats.permille(v, len(rs)) for k, v in kind.items()} if rs else {},
                     "featured_median_teams": stats.lower_median(feat_teams) if len(feat_teams) >= 3 else None, "featured_teams_known": len(feat_teams)})
    cash_rows = sorted(((r["prize_usd"], r["id"], r["title"], r["year"]) for r in rows if r["prize_usd"]), reverse=True)
    total = sum(c[0] for c in cash_rows)
    top10 = cash_rows[:10]
    top = {"total_cash": total, "n_cash": len(cash_rows), "top10_sum": sum(c[0] for c in top10),
           "top10_share_permille": stats.permille(sum(c[0] for c in top10), total) if total else None,
           "top10": [{"id": c[1], "title": c[2], "year": c[3], "prize_usd": c[0]} for c in top10]}
    return {"by_year": by_year, "eras": eras, "prize_top": top, "takeaways": _takeaways(eras, top, by_year),
            "basis": "data", "limits": ["Descriptive only: no cause is claimed for any change.", "Prizes are nominal dollars, not adjusted.",
                                         "Domain shares are over placed competitions; the unplaced count is shown per era.",
                                         "The final era is open-ended, so it covers fewer years."]}


def _delta_phrase(a: int, b: int) -> str:
    d = b - a
    return "up" if d > 0 else "down" if d < 0 else "unchanged"


def _takeaways(eras, top, by_year) -> list[dict]:
    out = []
    first, last = eras[0], eras[-1]
    mid = eras[2]
    if first["n"] and last["n"]:
        a, b = first["kind_share_permille"].get("Playground", 0), last["kind_share_permille"].get("Playground", 0)
        out.append({"id": "playground-share", "text": f"Playground competitions were {a / 10:.1f}% of listings in {first['era']} and {b / 10:.1f}% in {last['era']} "
                                                     f"({last['kind_counts']['Playground']} of {last['n']}).", "numbers": {"first": a, "last": b}})
    for d in ("tabular", "nlp", "cv"):
        a, b = mid["domain_share_permille"].get(d), last["domain_share_permille"].get(d)
        if a is not None and b is not None and mid["placed"] and last["placed"]:
            out.append({"id": f"share-{d}", "text": f"Among placed competitions the {d} share went from {a / 10:.1f}% in {mid['era']} to {b / 10:.1f}% in {last['era']} "
                                                    f"({_delta_phrase(a, b)}); unplaced were {mid['unplaced']} of {mid['n']} and {last['unplaced']} of {last['n']}.",
                        "numbers": {"from": a, "to": b}})
    if top["top10_share_permille"] is not None:
        out.append({"id": "prize-top10", "text": f"The ten largest cash prizes hold {top['top10_share_permille'] / 10:.1f}% of all {top['n_cash']} competitions' cash (nominal dollars).",
                    "numbers": {"share": top["top10_share_permille"]}})
    ft = [(e["era"], e["featured_median_teams"]) for e in eras if e["featured_median_teams"] is not None]
    if len(ft) >= 2:
        out.append({"id": "featured-median-teams", "text": "Median teams in Featured competitions by era: " + "; ".join(f"{n} {fmt}" for n, fmt in ft) + ".",
                    "numbers": {n: v for n, v in ft}})
    return out
