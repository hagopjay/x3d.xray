"""Ingest the kaggle-solutions listing (data/competitions.yml upstream, or an exported CSV) into dataset.json.

Upstream: github.com/faridrashidi/kaggle-solutions (MIT). Listing rows are written by its scripts from the Kaggle API; solution links are curated.

Columns: number,title,desc,kind,prize,team,metric,link,image,year,isHot,done,solutions
`solutions` is a Python-literal list of {rank, link, kind}: links to write-ups, never their text.

Rules (each one is also a ledger line, so nothing is dropped silently):
- unknown is not zero: a field that cannot be read becomes null with a reason; teams == 0 is unknown, not an empty field;
- prize: `$N` is USD; Swag / Knowledge / Kudos / Jobs are known non-cash (0 USD, typed); `Prizes`, `USD`, bare numbers, `-`
  are unknown amounts; other currencies are kept typed and never converted;
- solutions are only *listed* write-ups of a curated listing, not all that exist; for a competition not done they are unknown.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import io
import json
import re

NON_CASH = {"swag": "swag", "knowledge": "knowledge", "kudos": "kudos", "jobs": "jobs"}
KINDS = ("Featured", "Research", "Playground", "Analytics", "Recruitment", "Getting Started", "Masters")
METRIC_JUNK = {"", "-", "PostProcessorKernelDesc"}
REQUIRED = ("number", "title", "kind", "prize", "team", "metric", "link", "year", "done", "solutions")
CURRENCY = {"€": "EUR", "â‚¬": "EUR", "£": "GBP", "Â£": "GBP"}


class IngestError(Exception):
    pass


def _fix_mojibake(s: str) -> str:
    try:
        return s.encode("cp1252").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def parse_prize(raw: str) -> tuple[int | None, str, str | None]:
    """-> (usd, type, problem). usd None means unknown amount."""
    s = (raw or "").strip()
    low = s.lower()
    if low in NON_CASH:
        return 0, NON_CASH[low], None
    m = re.fullmatch(r"\$\s*([\d,]+)", s)
    if m:
        return int(m.group(1).replace(",", "")), "usd", None
    for sym, code in CURRENCY.items():
        if s.startswith(sym):
            return None, code.lower(), f"prize in {code} kept unconverted"
    if low == "prizes":
        return None, "prizes", "prizes announced without an amount"
    if re.fullmatch(r"[\d,]+", s):
        return None, "bare", "bare number without a currency"
    if s in ("", "-", "USD"):
        return None, "unknown", f"prize field {s!r} carries no amount"
    return None, "unknown", f"unreadable prize {s!r}"


def parse_teams(raw: str) -> tuple[int | None, str | None]:
    s = (raw or "").strip().replace(",", "")
    if re.fullmatch(r"\d+", s):
        n = int(s)
        return (n, None) if n > 0 else (None, "0 teams recorded: treated as unknown")
    return None, f"unreadable team count {raw!r}"


def parse_solutions(raw, done: bool) -> tuple[list[dict] | None, str | None]:
    if isinstance(raw, list):
        items = raw
    else:
        s = (raw or "").strip()
        if not s:
            items = []
        else:
            try:
                items = ast.literal_eval(s)
            except (ValueError, SyntaxError):
                return None, "solutions column is not a literal list"
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict) or not str(it.get("link", "")).strip():
            continue      # the listing's placeholders (rank "" and no link) are not solutions
        r = str(it.get("rank", "")).strip()
        out.append({"rank": int(r) if r.isdigit() else None, "link": str(it["link"]).strip(), "kind": str(it.get("kind", "")) or "unknown"})
    if not out and not done:
        return None, "not done: write-ups unknown"
    return out, None


def slug_of(link: str) -> str:
    m = re.search(r"/c/([^/?#]+)", link or "")
    return m.group(1) if m else ""


def normalize(row: dict) -> tuple[dict | None, list[str]]:
    problems: list[str] = []
    missing = [c for c in ("number", "title", "kind", "year") if not (row.get(c) or "").strip()]
    if missing:
        return None, [f"row dropped: missing {missing}"]
    num = row["number"].strip()
    if not num.isdigit():
        return None, [f"row dropped: number {num!r} is not an integer"]
    done = (row.get("done") or "").strip().lower() == "true"
    prize_raw, team_raw = row.get("prize", ""), row.get("team", "")
    if re.fullmatch(r"[\d,]+", prize_raw.strip()) and re.fullmatch(r"\$\s*[\d,]+", team_raw.strip()):
        problems.append(f"#{num}: prize and team columns were swapped ({prize_raw!r}, {team_raw!r}); repaired")
        prize_raw, team_raw = team_raw, prize_raw
    usd, ptype, pp = parse_prize(prize_raw)
    teams, tp = parse_teams(team_raw)
    sols, sp = parse_solutions(row.get("solutions", ""), done)
    metric = (row.get("metric") or "").strip()
    metric_raw = None if metric in METRIC_JUNK else _fix_mojibake(metric)
    year = int(row["year"]) if (row.get("year") or "").strip().isdigit() else None
    kind = row["kind"].strip()
    for p in (pp, tp, sp):
        if p and "not done" not in p:
            problems.append(f"#{num}: {p}")
    if kind not in KINDS:
        problems.append(f"#{num}: unknown kind {kind!r}")
    if metric_raw is None:
        problems.append(f"#{num}: no usable metric ({metric!r})")
    link = (row.get("link") or "").strip()
    rec = {
        "id": int(num), "slug": slug_of(link), "title": _fix_mojibake(row["title"].strip()), "desc": _fix_mojibake((row.get("desc") or "").strip()),
        "kind": kind, "year": year, "done": done, "hot": (row.get("isHot") or "").strip().lower() == "true",
        "prize_usd": usd, "prize_type": ptype, "teams": teams, "metric_raw": metric_raw, "link": link,
        "solutions": sols,
    }
    return rec, problems


def _scalar(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] == '"':
        try:
            return json.loads(v)
        except ValueError:
            return v[1:-1]
    if len(v) >= 2 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return v


def read_yaml(text: str) -> list[dict]:
    """The listing's YAML (data/competitions.yml), which has one rigid shape, read without a YAML library:
    `competitions:` then `  - key: value` items, with `solutions:` holding `      - rank/link/kind` items."""
    rows: list[dict] = []
    cur: dict | None = None
    sol: dict | None = None
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#") or line.strip() == "competitions:":
            continue
        indent = len(line) - len(line.lstrip(" "))
        body = line.strip()
        if indent == 2 and body.startswith("- "):
            cur = {"solutions": []}
            rows.append(cur)
            sol = None
            body = body[2:]
            indent = 4
        elif cur is None:
            raise IngestError(f"line {n}: item expected before {body[:30]!r}")
        if indent >= 6 and cur is not None:
            if body.startswith("- "):
                sol = {}
                cur["solutions"].append(sol)
                body = body[2:]
            if sol is None or ":" not in body:
                continue
            k, _, v = body.partition(":")
            sol[k.strip()] = _scalar(v)
        elif ":" in body:
            k, _, v = body.partition(":")
            if k.strip() != "solutions":
                cur[k.strip()] = _scalar(v)
    return rows


def read_rows(text: str, fmt: str = "csv") -> list[dict]:
    if fmt == "yaml":
        rows = read_yaml(text)
        fields = set().union(*(r.keys() for r in rows)) if rows else set()
        missing = [c for c in REQUIRED if c not in fields]
    else:
        rd = csv.DictReader(io.StringIO(text))
        missing = [c for c in REQUIRED if c not in (rd.fieldnames or [])]
        rows = list(rd) if not missing else []
    if missing:
        raise IngestError(f"columns missing from the listing: {missing}")
    return rows


def ingest_text(text: str, source: str = "kaggle_competitions.csv", synthetic: bool = False, fmt: str | None = None) -> dict:
    fmt = fmt or ("yaml" if source.endswith((".yml", ".yaml")) else "csv")
    rows = read_rows(text, fmt)
    recs, problems, dropped = [], [], []
    seen_ids: set[int] = set()
    for row in rows:
        rec, pr = normalize(row)
        problems += pr
        if rec is None:
            dropped.append(pr[0])
            continue
        if rec["id"] in seen_ids:
            dropped.append(f"#{rec['id']}: duplicate number")
            continue
        seen_ids.add(rec["id"])
        recs.append(rec)
    recs.sort(key=lambda r: r["id"])
    titles: dict[str, list[int]] = {}
    for r in recs:
        titles.setdefault(r["title"].lower(), []).append(r["id"])
    dup_titles = {t: ids for t, ids in sorted(titles.items()) if len(ids) > 1}
    return {
        "source": {"file": source, "format": fmt, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "rows_read": len(rows), "synthetic": synthetic},
        "competitions": recs,
        "ledger": ledger(recs, problems, dropped, dup_titles),
    }


def ledger(recs: list[dict], problems: list[str], dropped: list[str], dup_titles: dict) -> dict:
    n = len(recs)

    def known(f):
        return sum(1 for r in recs if r[f] is not None)

    kinds: dict[str, int] = {}
    ptypes: dict[str, int] = {}
    for r in recs:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        ptypes[r["prize_type"]] = ptypes.get(r["prize_type"], 0) + 1
    return {
        "n": n,
        "known": {f: known(f) for f in ("year", "teams", "prize_usd", "metric_raw", "solutions")},
        "unknown": {f: n - known(f) for f in ("year", "teams", "prize_usd", "metric_raw", "solutions")},
        "kinds": dict(sorted(kinds.items())),
        "prize_types": dict(sorted(ptypes.items())),
        "dropped": dropped,
        "problems": problems,
        "duplicate_titles": {t: ids for t, ids in dup_titles.items()},
        "limits": [
            "solutions are links to write-ups in a curated listing, not their text, and not every write-up that exists",
            "a team count of 0 or unreadable is unknown; a prize that is not a dollar amount is typed and not converted",
            "no dates beyond the year: no duration, no timing analysis",
        ],
    }
