"""python -m x3dray kaggle <step>: fixture | ingest | analyze | build | all."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

from . import analyze, ingest, page, scene, synthetic

XITE_CDN = "https://cdn.jsdelivr.net/npm/x_ite@16.7.0/dist/x_ite.min.js"


def _w(path, obj, compact=False):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, separators=(",", ":") if compact else None, indent=None if compact else 1)
        fh.write("\n")


def _r(d, name):
    p = os.path.join(d, name)
    if not os.path.exists(p):
        raise SystemExit(f"{p} is missing: run the step that writes it first")
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def cmd_fixture(a):
    os.makedirs(a.out, exist_ok=True)
    p = os.path.join(a.out, "competitions.yml")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(synthetic.make_yaml(a.seed, a.n))
    print(f"fixture: {a.n} SYNTHETIC competitions (seed {a.seed}) -> {p}")
    return 0


def cmd_ingest(a):
    with open(a.input, encoding="utf-8") as fh:
        text = fh.read()
    ds = ingest.ingest_text(text, os.path.basename(a.input), synthetic=a.synthetic)
    _w(os.path.join(a.data, "kaggle.dataset.json"), ds, compact=True)
    l = ds["ledger"]
    print(f"ingest: {l['n']} competitions; unknown teams {l['unknown']['teams']}, prize {l['unknown']['prize_usd']}, metric {l['unknown']['metric_raw']}, "
          f"solutions {l['unknown']['solutions']}; {len(l['problems'])} ledger lines, {len(l['dropped'])} dropped -> {a.data}")
    return 0


def cmd_analyze(a):
    ds = _r(a.data, "kaggle.dataset.json")
    an = analyze.analyze(ds)
    _w(os.path.join(a.data, "kaggle.analysis.json"), an, compact=True)
    ls = an["looks"]["looks"]
    print("analyze: grades " + ", ".join(f"{g}={sum(1 for l in ls if l['grade'] == g)}" for g in ("confirmed", "likely", "suspected", "none"))
          + f"; value map {an['value_map']['counts']}; unplaced domain {an['domains']['counts'].get('unknown', 0)}; metrics resolved {an['metrics']['resolved']}")
    return 0


def cmd_build(a):
    ds, an = _r(a.data, "kaggle.dataset.json"), _r(a.data, "kaggle.analysis.json")
    os.makedirs(a.out, exist_ok=True)
    syn = bool(ds["source"].get("synthetic"))
    xml, L = scene.build(an["competitions"], an["value_map"], synthetic=syn)
    with open(os.path.join(a.out, "kaggle.x3d"), "w", encoding="utf-8") as fh:
        fh.write(xml)
    _w(os.path.join(a.out, "kaggle.layout.json"), L, compact=True)
    xite = XITE_CDN
    if a.xite:
        dst = os.path.join(a.out, "x_ite")
        shutil.copytree(a.xite, dst, dirs_exist_ok=True)
        xite = "x_ite/x_ite.min.js"
    with open(os.path.join(a.out, "world.html"), "w", encoding="utf-8") as fh:
        fh.write(page.WORLD.replace("__XITE__", xite))
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page.build(ds, an, a.title))
    sz = os.path.getsize(os.path.join(a.out, "index.html")) // 1024
    print(f"build: index.html ({sz} KB, self-contained), kaggle.x3d ({len(xml) // 1024} KB, {len(L['items'])} competitions), world.html -> {a.out}")
    return 0


def cmd_all(a):
    for fn, ns in ((cmd_ingest, a), (cmd_analyze, a), (cmd_build, a)):
        if fn(ns):
            return 1
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="x3dray kaggle", description=__doc__)
    sp = p.add_subparsers(dest="step", required=True)
    f = sp.add_parser("fixture")
    f.add_argument("--out", required=True), f.add_argument("--seed", type=int, default=1), f.add_argument("--n", type=int, default=240)
    f.set_defaults(fn=cmd_fixture)
    for name, fn in (("ingest", cmd_ingest), ("analyze", cmd_analyze), ("build", cmd_build), ("all", cmd_all)):
        q = sp.add_parser(name)
        q.add_argument("--data", required=True, help="working folder for kaggle.dataset.json and kaggle.analysis.json")
        if name in ("ingest", "all"):
            q.add_argument("--input", required=True, help="data/competitions.yml from faridrashidi/kaggle-solutions, or an exported CSV")
            q.add_argument("--synthetic", action="store_true", help="mark the dataset as synthetic (fixtures)")
        if name in ("build", "all"):
            q.add_argument("--out", required=True)
            q.add_argument("--title", default="Kaggle competition intelligence")
            q.add_argument("--xite", default=None, help="optional local X_ITE dist folder to vendor for offline 3D")
        q.set_defaults(fn=fn)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
