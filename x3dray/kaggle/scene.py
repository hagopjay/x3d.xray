"""The value map as an X3D 4.0 world you fly through. No model.

x = log10 teams, y = log10 cash prize (zero-cash on a shelf below the lowest prize), z = year (time recedes). Sphere size = listed
write-ups (unknown: small and see-through, never zero); colour = domain. Every competition is a DEF'd Transform carrying its record
as MetadataString, and layout.json lists the same positions so a page or a verifier can pick, fly and check.
"""
from __future__ import annotations

import hashlib
import json
import math
from xml.sax.saxutils import quoteattr

from . import tagger

SX, SY, SZ = 6.0, 5.0, 1.1
YEAR0 = 2010


def _col(h: str) -> str:
    h = h.lstrip("#")
    return " ".join(f"{int(h[i:i+2], 16) / 255:.3f}" for i in (0, 2, 4))


def _def(cid: int) -> str:
    return f"C{cid}"


def layout(rows: list[dict], vm: dict) -> dict:
    cash = [r["prize_usd"] for r in rows if r["prize_usd"] and r["teams"]]
    lo = math.log10(min(cash)) if cash else 2.0
    shelf = lo - 1.0
    pos = {}
    for r in rows:
        if str(r["id"]) not in vm["quadrant"]:
            continue
        x = (math.log10(r["teams"]) - 1.0) * SX
        yv = math.log10(r["prize_usd"]) if r["prize_usd"] > 0 else shelf
        y = (yv - shelf) * SY
        z = -((r["year"] or YEAR0) - YEAR0) * SZ
        size = 0.18 + 0.07 * math.sqrt(r["solutions_n"]) if r["solutions_n"] else 0.14
        pos[r["id"]] = {"pos": [round(x, 3), round(y, 3), round(z, 3)], "r": round(min(size, 0.7), 3), "quadrant": vm["quadrant"][str(r["id"])]}
    mt = vm["median_teams"] or 1
    mp = vm["median_cash_prize"] or 1
    mx = (math.log10(mt) - 1.0) * SX
    my = (math.log10(mp) - shelf) * SY
    return {"items": pos, "median_plane": {"x": round(mx, 3), "y": round(my, 3)}, "shelf_log10": round(shelf, 3), "scale": [SX, SY, SZ]}


def build(rows: list[dict], vm: dict, title: str = "Kaggle value map", synthetic: bool = False) -> tuple[str, dict]:
    L = layout(rows, vm)
    pal = tagger.palette()
    by_id = {r["id"]: r for r in rows}
    xs = [p["pos"][0] for p in L["items"].values()] or [0]
    ys = [p["pos"][1] for p in L["items"].values()] or [0]
    zs = [p["pos"][2] for p in L["items"].values()] or [0]
    xmax, ymax, zmin = max(xs) + 2, max(ys) + 2, min(zs) - 2
    mx, my = L["median_plane"]["x"], L["median_plane"]["y"]
    o = [f"<?xml version='1.0' encoding='UTF-8'?>",
         "<X3D profile='Interchange' version='4.0' xmlns:xsd='http://www.w3.org/2001/XMLSchema-instance' xsd:noNamespaceSchemaLocation='https://www.web3d.org/specifications/x3d-4.0.xsd'>",
         "<head>", "<component name='Text' level='1'/>", f"<meta name='title' content={quoteattr(title)}/>", "<meta name='generator' content='x3dray kaggle'/>",
         f"<meta name='synthetic' content='{'true' if synthetic else 'false'}'/>", "</head><Scene>",
         "<NavigationInfo type='\"EXAMINE\" \"FLY\" \"ANY\"' speed='4'/>", "<Background skyColor='0.043 0.078 0.11'/>",
         "<DirectionalLight direction='-0.3 -0.6 -0.7' intensity='0.9'/>"]
    th, dist = 0.6, max(xmax, ymax) * 1.7           # an angled view round the centre, so the year axis recedes visibly
    cx, cy, cz = xmax / 2, ymax / 2, zmin / 2
    views = [("Overview", f"{xmax/2:.2f} {ymax/2:.2f} {max(xmax,ymax)*1.6:.2f}", "0 0 1 0"),
             ("Depth (years recede)", f"{cx + dist * math.sin(th):.2f} {cy:.2f} {cz + dist * math.cos(th):.2f}", f"0 1 0 {th}"),
             ("Hidden gems (high prize, small crowd)", f"{mx/2:.2f} {(my+ymax)/2:.2f} 22", "0 0 1 0"),
             ("Gold rush (high prize, big crowd)", f"{(mx+xmax)/2:.2f} {(my+ymax)/2:.2f} 22", "0 0 1 0"),
             ("Through time (from 2010 forward)", f"{xmax/2:.2f} {ymax/2:.2f} 12", "0 0 1 0")]
    for name, p, ori in views:
        o.append(f"<Viewpoint description={quoteattr(name)} position='{p}' orientation='{ori}'/>")
    # axes
    o.append("<Shape><Appearance><Material emissiveColor='0.55 0.64 0.70'/></Appearance><IndexedLineSet coordIndex='0 1 -1 0 2 -1 0 3 -1'>"
             f"<Coordinate point='0 0 0 {xmax:.2f} 0 0 0 {ymax:.2f} 0 0 0 {zmin:.2f}'/></IndexedLineSet></Shape>")
    for txt, p in (("teams (log) →", f"{xmax:.1f} -0.8 0"), ("cash prize (log) ↑", f"-0.5 {ymax:.1f} 0"), ("year (2010 → later)", f"0 -0.8 {zmin:.1f}"),
                   ("no cash prize (shelf)", "-0.5 -0.9 0")):
        o.append(f"<Transform translation='{p}'><Shape><Appearance><Material diffuseColor='0.86 0.91 0.94'/></Appearance><Text string={quoteattr(chr(34)+txt+chr(34))}><FontStyle size='0.6'/></Text></Shape></Transform>")
    # median planes (the quadrant boundaries), translucent
    o.append(f"<Transform translation='{mx} {ymax/2:.2f} {zmin/2:.2f}'><Shape><Appearance><Material diffuseColor='0.9 0.8 0.4' transparency='0.88'/></Appearance><Box size='0.05 {ymax:.2f} {abs(zmin):.2f}'/></Shape></Transform>")
    o.append(f"<Transform translation='{xmax/2:.2f} {my} {zmin/2:.2f}'><Shape><Appearance><Material diffuseColor='0.9 0.8 0.4' transparency='0.88'/></Appearance><Box size='{xmax:.2f} 0.05 {abs(zmin):.2f}'/></Shape></Transform>")
    for cid in sorted(L["items"]):
        it, r = L["items"][cid], by_id[cid]
        meta = {"id": cid, "title": r["title"], "kind": r["kind"], "year": r["year"], "teams": r["teams"], "prize_usd": r["prize_usd"],
                "solutions_listed": r["solutions_n"], "domain": r["primary"], "quadrant": it["quadrant"]}
        mj = json.dumps(json.dumps(meta, sort_keys=True, separators=(",", ":"), ensure_ascii=True), ensure_ascii=True)
        tr = 0.6 if r["solutions_n"] is None else 0.0
        c = _col(pal.get(r["primary"], pal["unknown"])["color"])
        o.append(f"<Transform DEF='{_def(cid)}' translation='{it['pos'][0]} {it['pos'][1]} {it['pos'][2]}'>"
                 f"<MetadataString containerField='metadata' name='competition' value={quoteattr(mj)}/>"
                 f"<Shape><Appearance><Material diffuseColor='{c}' transparency='{tr}'/></Appearance><Sphere radius='{it['r']}'/></Shape></Transform>")
    o.append("</Scene></X3D>")
    xml = "\n".join(o) + "\n"
    L["sha256"] = hashlib.sha256(xml.encode()).hexdigest()
    return xml, L
