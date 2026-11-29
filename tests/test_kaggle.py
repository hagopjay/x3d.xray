"""The Kaggle lane: ingest rules, codex, tagger, declared looks, value map, scene, page and the CLI, all on synthetic data."""
import hashlib
import json
import os
import tempfile
import unittest
import xml.dom.minidom as minidom
from fractions import Fraction

from x3dray.kaggle import analyze, cli, codex, demos, exposure, guide, ingest, insights, page, planner, scene, synthetic, tagger, triage


def yaml_row(num, title="T", kind="Featured", prize='"$10,000"', team='"500"', metric='"Log Loss"', year="2020", done="true", sols=None, desc="d"):
    lines = [f'  - number: "{num}"', f'    title: "{title}"', f'    desc: "{desc}"', f'    kind: "{kind}"', f"    prize: {prize}", f"    team: {team}",
             f"    metric: {metric}", f'    link: "https://www.kaggle.com/c/t{num}"', '    image: "/x.webp"', f'    year: "{year}"', '    isHot: "false"', f'    done: "{done}"', "    solutions:"]
    for r, l in sols or []:
        lines += [f'      - rank: "{r}"', f'        link: "{l}"', '        kind: "description"']
    return "\n".join(lines) + "\n"


def listing(*rows):
    return "competitions:\n" + "".join(rows)


class TestIngest(unittest.TestCase):
    def test_prize_rules(self):
        self.assertEqual(ingest.parse_prize("$25,000")[:2], (25000, "usd"))
        self.assertEqual(ingest.parse_prize("Swag")[:2], (0, "swag"))
        self.assertEqual(ingest.parse_prize("Knowledge")[:2], (0, "knowledge"))
        self.assertIsNone(ingest.parse_prize("Prizes")[0])          # announced without an amount: unknown, not zero
        self.assertIsNone(ingest.parse_prize("USD")[0])
        self.assertIsNone(ingest.parse_prize("2,654")[0])
        self.assertEqual(ingest.parse_prize("â‚¬5,000")[:2], (None, "eur"))   # kept typed, never converted
        self.assertIsNone(ingest.parse_prize("-")[0])

    def test_teams_zero_is_unknown(self):
        self.assertEqual(ingest.parse_teams("2,722")[0], 2722)
        self.assertIsNone(ingest.parse_teams("0")[0])
        self.assertIsNone(ingest.parse_teams("$55,000")[0])

    def test_swapped_columns_repaired_and_logged(self):
        d = ingest.ingest_text(listing(yaml_row(1, prize='"2,654"', team='"$55,000"')), "x.yml")
        r = d["competitions"][0]
        self.assertEqual((r["teams"], r["prize_usd"]), (2654, 55000))
        self.assertTrue(any("swapped" in p for p in d["ledger"]["problems"]))

    def test_solutions_unknown_vs_empty(self):
        d = ingest.ingest_text(listing(yaml_row(1, done="true"), yaml_row(2, done="false"),
                                       yaml_row(3, done="true", sols=[(1, "https://www.kaggle.com/c/t3/discussion/9")])), "x.yml")
        by = {r["id"]: r for r in d["competitions"]}
        self.assertEqual(by[1]["solutions"], [])        # finished, none listed: a known zero
        self.assertIsNone(by[2]["solutions"])           # not finished: unknown
        self.assertEqual(len(by[3]["solutions"]), 1)

    def test_placeholder_solution_is_not_a_solution(self):
        text = listing(yaml_row(1, done="false") + '      - rank: ""\n')
        self.assertIsNone(ingest.ingest_text(text, "x.yml")["competitions"][0]["solutions"])

    def test_metric_junk_is_unknown(self):
        d = ingest.ingest_text(listing(yaml_row(1, metric='"-"'), yaml_row(2, metric='"PostProcessorKernelDesc"')), "x.yml")
        self.assertTrue(all(r["metric_raw"] is None for r in d["competitions"]))

    def test_missing_columns_refused(self):
        with self.assertRaises(ingest.IngestError):
            ingest.ingest_text("number,title\n1,x\n", "x.csv")

    def test_duplicate_number_dropped_and_logged(self):
        d = ingest.ingest_text(listing(yaml_row(1), yaml_row(1, title="again")), "x.yml")
        self.assertEqual(len(d["competitions"]), 1)
        self.assertEqual(len(d["ledger"]["dropped"]), 1)

    def test_yaml_and_csv_agree(self):
        import csv, io
        y = synthetic.make_yaml(4, 60)
        a = ingest.ingest_text(y, "s.yml")
        rows = ingest.read_yaml(y)
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=["number", "title", "desc", "kind", "prize", "team", "metric", "link", "image", "year", "isHot", "done", "solutions"])
        w.writeheader()
        for r in rows:
            r = dict(r)
            r["solutions"] = repr([s for s in r["solutions"]]) if r["solutions"] else ""
            w.writerow(r)
        b = ingest.ingest_text(buf.getvalue(), "s.csv")
        self.assertEqual(a["competitions"], b["competitions"])


class TestCodexAndTagger(unittest.TestCase):
    def test_codex_variants(self):
        for raw, key in [("Area Under Receiver Operating Characteristic Curve", "auc"), ("Mean Columnwise Area Under Receiver Operating Characteristic Curve", "auc"),
                         ("Roc Auc Score", "auc"), ("Multiclass Loss (Deprecated)", "logloss"), ("Root Mean Squared Logarithmic Error", "rmsle"),
                         ("Root Mean Squared Error", "rmse"), ("QuadraticWeightedKappa", "qwk"), ("Mean F-Score Beta", "f1"), ("SMAPE", "smape"),
                         ("Normalized Gini Index", "gini")]:
            self.assertEqual(codex.resolve(raw)["key"], key, raw)

    def test_codex_unknown_stays_unknown(self):
        for raw in ("Halite", "Custom Evaluation Metric", "", None):
            self.assertIsNone(codex.resolve(raw))

    def test_codex_directions(self):
        self.assertEqual(codex.resolve("Log Loss")["direction"], "min")
        self.assertEqual(codex.resolve("Area Under ROC")["direction"], "max")

    def test_tagger_evidence_and_multilabel(self):
        t = tagger.tag({"title": "Skin Cancer Detection from Photos", "desc": "", "metric_raw": None, "slug": ""})
        self.assertEqual(t["primary"], "cv")
        self.assertTrue(all("term" in e and "field" in e for e in t["evidence"]))

    def test_unplaced_is_unknown_not_other(self):
        t = tagger.tag({"title": "Mystery Challenge", "desc": "Open Task", "metric_raw": None, "slug": ""})
        self.assertEqual((t["primary"], t["domains"]), ("unknown", []))

    def test_playground_is_not_a_game(self):
        t = tagger.tag({"title": "Playground Series - Season 5", "desc": "Regression with an Insurance Dataset", "metric_raw": None, "slug": ""})
        self.assertNotIn("rl_games", t["domains"])

    def test_word_boundaries(self):
        self.assertEqual(tagger.tag({"title": "Catalog Hunt", "desc": "", "metric_raw": None, "slug": ""})["primary"], "unknown")


def rows_from(text):
    return analyze.enrich(ingest.ingest_text(text, "x.yml"))


class TestLooks(unittest.TestCase):
    def planted(self, shift):
        parts = []
        n = 0
        for kind, base in (("Featured", 1000), ("Playground", 1000 + shift)):
            for i in range(60):
                n += 1
                parts.append(yaml_row(n, kind=kind, team=f'"{base + (i * 37) % 400 + (i % 7) * 11}"', year=str(2012 + i % 12), prize='"$10,000"' if kind == "Featured" else '"Swag"'))
        return listing(*parts)

    def test_planted_effect_is_found_and_graded(self):
        rows = rows_from(self.planted(shift=2500))
        res = analyze.run_looks(rows)
        l = next(x for x in res["looks"] if x["id"] == "kind:teams:featured-vs-playground")
        self.assertTrue(l["ran"])
        self.assertEqual(l["direction"], "b_higher")
        self.assertEqual(l["grade"], "confirmed", l)

    def test_null_gets_no_grade(self):
        rows = rows_from(self.planted(shift=0))
        l = next(x for x in analyze.run_looks(rows)["looks"] if x["id"] == "kind:teams:featured-vs-playground")
        self.assertEqual(l["grade"], "none")

    def test_family_size_is_fixed_and_unrunnable_looks_count(self):
        res = analyze.run_looks(rows_from(listing(yaml_row(1))))
        self.assertEqual(res["m"], 8)
        self.assertEqual(len(res["looks"]), 8)
        self.assertTrue(all(not l["ran"] and l["p"] == "1" and l["grade"] == "none" for l in res["looks"]))

    def test_manifest_is_hashed(self):
        self.assertEqual(analyze.MANIFEST_SHA, hashlib.sha256(json.dumps(analyze.LOOKS, sort_keys=True).encode()).hexdigest())

    def test_deterministic(self):
        rows = rows_from(self.planted(shift=300))
        a = json.dumps(analyze.run_looks(rows), sort_keys=True)
        b = json.dumps(analyze.run_looks(rows), sort_keys=True)
        self.assertEqual(a, b)

    def test_grade_function_order(self):
        base = {"ran": True, "delta_permille": 500, "p": "1/2001", "checks": {"a": {"ok": True}}}
        self.assertEqual(analyze.grade(base, Fraction(1, 100))[0], "confirmed")
        self.assertEqual(analyze.grade(base, Fraction(3, 40))[0], "likely")                   # q between 1/20 and 1/10
        self.assertEqual(analyze.grade(base, Fraction(1, 5))[0], "suspected")
        self.assertEqual(analyze.grade(dict(base, delta_permille=50), Fraction(1, 100))[0], "none")
        self.assertEqual(analyze.grade(dict(base, p="1/10"), Fraction(1, 100))[0], "none")
        self.assertEqual(analyze.grade(dict(base, checks={"a": {"ok": False}}), Fraction(1, 100))[0], "likely")
        self.assertEqual(analyze.grade(dict(base, checks={"a": {"ok": None}}), Fraction(1, 100))[0], "likely")
        self.assertEqual(analyze.grade({"ran": False, "reason": "x"}, None)[0], "none")


class TestValueMapAndScene(unittest.TestCase):
    def setUp(self):
        text = listing(yaml_row(1, team='"100"', prize='"$1,000"'), yaml_row(2, team='"5000"', prize='"$1,000"'), yaml_row(3, team='"100"', prize='"$90,000"'),
                       yaml_row(4, team='"5000"', prize='"$90,000"'), yaml_row(5, team='"300"', prize='"Swag"', kind="Playground"),
                       yaml_row(6, team='"0"', prize='"$5,000"'), yaml_row(7, team='"200"', prize='"Prizes"'),
                       yaml_row(8, team='"150"', prize='"$2,000"'), yaml_row(9, team='"4000"', prize='"$2,000"'))
        self.rows = rows_from(text)
        self.vm = analyze.value_map(self.rows)

    def test_unknown_is_not_plotted(self):
        self.assertNotIn("6", self.vm["quadrant"])      # teams unknown
        self.assertNotIn("7", self.vm["quadrant"])      # prize amount unknown
        self.assertEqual(self.vm["unplotted"], {"teams_unknown": 1, "prize_unknown": 1})

    def test_quadrants(self):
        q = self.vm["quadrant"]
        self.assertEqual(q["3"], "hidden_gem")
        self.assertEqual(q["4"], "gold_rush")
        self.assertEqual(q["2"], "community")
        self.assertEqual(q["1"], "niche")

    def test_zero_cash_sits_on_a_shelf_below_every_prize(self):
        L = scene.layout(self.rows, self.vm)
        ys = {i: p["pos"][1] for i, p in L["items"].items()}
        self.assertEqual(ys[5], 0.0)
        self.assertTrue(all(y > 0 for i, y in ys.items() if i != 5))

    def test_scene_is_wellformed_unique_and_quotes_safe(self):
        rows = rows_from(listing(yaml_row(1, title='Evil "quote" & <tag>', team='"100"'), yaml_row(2, team='"9000"', prize='"$50,000"')))
        vm = analyze.value_map(rows)
        xml, L = scene.build(rows, vm, title='A & "B"')
        doc = minidom.parseString(xml.encode())
        defs = [e.getAttribute("DEF") for e in doc.getElementsByTagName("Transform") if e.getAttribute("DEF")]
        self.assertEqual(sorted(defs), ["C1", "C2"])
        self.assertIn("Evil", xml)
        self.assertEqual(len(L["items"]), 2)

    def test_text_nodes_are_declared_because_the_interchange_profile_lacks_them(self):
        # found by rendering in X_ITE: without the component statement the labels fail to parse
        _ds, an = synthetic_analysis()
        x = scene.build(an["competitions"], an["value_map"], "t", True)[0]
        dom = minidom.parseString(x)
        self.assertTrue(dom.getElementsByTagName("Text"))
        comps = [c.getAttribute("name") for c in dom.getElementsByTagName("component")]
        self.assertIn("Text", comps)

    def test_unknown_write_ups_are_drawn_small_and_see_through(self):
        rows = rows_from(listing(yaml_row(1, done="false", team='"100"')))
        xml, L = scene.build(rows, analyze.value_map(rows))
        self.assertIn("transparency='0.6'", xml)


class TestClaimsAndPlanner(unittest.TestCase):
    def test_unmeasured_claims_carry_no_numbers(self):
        a = analyze.analyze(ingest.ingest_text(synthetic.make_yaml(2, 120), "s.yml", synthetic=True))
        un = [c for c in a["claims"] if c["status"] == "unmeasured"]
        self.assertGreaterEqual(len(un), 6)
        self.assertTrue(all("numbers" not in c and c["basis"] == "lore" for c in un))
        self.assertTrue(all("numbers" in c and c["basis"] == "data" for c in a["claims"] if c["status"] != "unmeasured"))

    def test_cost_estimate_is_arithmetic_and_unknown_stays_zero(self):
        e = planner.estimate(100, 0.42, attempts=2)
        self.assertEqual((e["gpu_usd"], e["llm_usd"], e["total_usd"]), (84.0, 0.0, 84.0))
        self.assertEqual(planner.estimate(10, 0.0)["total_usd"], 0.0)       # the free tier costs nothing
        e = planner.estimate(0, 0, llm_in_mtok=10, llm_out_mtok=2, usd_per_mtok_in=3, usd_per_mtok_out=15)
        self.assertEqual(e["llm_usd"], 60.0)

    def test_every_evidence_item_has_source_date_caveat(self):
        for e in planner.EVIDENCE:
            self.assertTrue(e["url"].startswith("https://") and e["read"] and e["caveat"] and e["who"])


class TestCli(unittest.TestCase):
    def test_end_to_end_synthetic_and_page_safety(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(cli.main(["fixture", "--out", t, "--seed", "5", "--n", "90"]), 0)
            self.assertEqual(cli.main(["all", "--input", os.path.join(t, "competitions.yml"), "--synthetic", "--data", os.path.join(t, "d"), "--out", os.path.join(t, "o")]), 0)
            for f in ("index.html", "kaggle.x3d", "kaggle.layout.json", "world.html"):
                self.assertTrue(os.path.exists(os.path.join(t, "o", f)), f)
            with open(os.path.join(t, "o", "index.html"), encoding="utf-8") as fh:
                html = fh.read()
            self.assertIn("SYNTHETIC DATA", html)
            self.assertEqual(html.count("</script>"), 2)       # the data block and the code block, nothing a title can add
            with open(os.path.join(t, "d", "kaggle.analysis.json"), "rb") as fh:
                a1 = fh.read()
            cli.main(["analyze", "--data", os.path.join(t, "d")])
            with open(os.path.join(t, "d", "kaggle.analysis.json"), "rb") as fh:
                self.assertEqual(a1, fh.read())

    def test_hostile_title_cannot_break_out_of_the_data_block(self):
        text = listing(yaml_row(1, title="x</script><script>alert(1)</script>"))
        ds = ingest.ingest_text(text, "x.yml")
        html = page.build(ds, analyze.analyze(ds))
        self.assertEqual(html.count("</script>"), 2)

    def test_missing_step_output_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(SystemExit):
            cli.main(["analyze", "--data", t])


def synthetic_analysis(seed=3, n=160):
    ds = ingest.ingest_text(synthetic.make_yaml(seed, n), "synthetic.yml", True)
    return ds, analyze.analyze(ds)


class TestDemos(unittest.TestCase):
    def test_logloss_costs_rise_as_the_true_class_gets_less_likely(self):
        costs = [r["cost"] for r in demos.logloss_cost()["rows"]]
        self.assertEqual(costs, sorted(costs))
        self.assertAlmostEqual(costs[3], 0.693, places=3)               # -ln(0.5)

    def test_auc_ignores_monotone_transforms_and_rank_blend_is_not_dominated(self):
        d = demos.auc_rank_blend()["auc"]
        self.assertEqual(d["model_a"], d["model_a_cubed"])
        self.assertGreater(d["rank_blend"], d["mean_blend"])
        self.assertAlmostEqual(d["mean_blend"], d["model_b"], delta=0.01)   # the wide-scale model dominates a plain mean

    def test_auc_function_on_known_cases(self):
        self.assertEqual(demos.auc([1, 2, 3, 4], [0, 0, 1, 1]), 1.0)
        self.assertEqual(demos.auc([1, 1, 1, 1], [0, 1, 0, 1]), 0.5)      # all ties
        self.assertEqual(demos.auc([4, 3, 2, 1], [0, 0, 1, 1]), 0.0)

    def test_blend_variance_matches_the_formula(self):
        g = demos.blend_variance()["grid"]
        self.assertEqual(g["0.0"]["10"], 0.1)
        self.assertEqual(g["0.5"]["1"], 1.0)
        self.assertAlmostEqual(g["0.9"]["10"], (1 + 9 * 0.9) / 10, places=3)

    def test_expected_maximum_of_normals_matches_known_values(self):
        v = demos.winners_curse()["values"]
        self.assertAlmostEqual(v["2"], 0.564, places=2)                    # 1 / sqrt(pi)
        self.assertAlmostEqual(v["10"], 1.539, places=2)
        self.assertEqual(sorted(v.values()), list(v.values()))

    def test_demos_are_deterministic_and_prose_cites_computed_numbers(self):
        a, b = demos.all_demos(), demos.all_demos()
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        w = demos.winners_curse()
        self.assertIn(str(w["values"]["850"]), w["reading"])


class TestGuide(unittest.TestCase):
    def test_every_entry_is_complete_and_references_exist(self):
        g = guide.build()
        secs = {s["id"] for s in g["sections"]}
        ids = set()
        for e in g["entries"]:
            self.assertIn(e["section"], secs)
            self.assertIn(e["basis"], ("lore", "calc", "tool"))
            for k in ("title", "one_line", "mechanism", "fails_when", "check"):
                self.assertTrue(e[k].strip(), (e["id"], k))
            self.assertTrue(e["do"])
            self.assertNotIn(e["id"], ids)
            ids.add(e["id"])
            if e["demo"]:
                self.assertIn(e["demo"], g["demos"])
                self.assertEqual(e["basis"], "calc")
        for e in g["entries"]:
            for s in e["see"]:
                self.assertIn(s, ids | {"metric-table"})

    def test_every_codex_metric_has_a_reward_and_a_check(self):
        for m in guide.metric_table():
            for k in ("rewards", "punishes", "pitfall", "check"):
                self.assertTrue(m.get(k), (m["key"], k))

    def test_every_demo_states_what_it_does_not_show(self):
        for d in demos.all_demos():
            self.assertTrue(d["does_not_show"].strip() and d["heuristic"].strip() and d["basis"] == "calc", d["id"])


class TestExposureAndTriage(unittest.TestCase):
    base = {"primary": "tabular", "metric": "auc", "kind": "Playground", "year": 2025}

    def test_exposure_orders_by_declared_traits(self):
        hi = exposure.score(self.base)
        lo = exposure.score({"primary": "cv", "metric": "dice_iou", "kind": "Featured", "year": 2015})
        self.assertEqual((hi["band"], hi["score_permille"], hi["coverage_permille"]), ("high", 1000, 1000))
        self.assertEqual(lo["band"], "low")

    def test_unknown_traits_leave_the_mean_and_are_not_scored_zero(self):
        r = exposure.score({"primary": "unknown", "metric": None, "kind": "Playground", "year": 2025})
        self.assertIsNone(r["traits"]["tabularity"])
        self.assertIsNone(r["traits"]["standard_metric"])
        self.assertEqual(r["score_permille"], 1000)                         # only the readable traits count, and both are 1000
        self.assertEqual(r["coverage_permille"], (3 + 2) * 1000 // 11)
        self.assertIsNone(exposure.score({"primary": "unknown", "metric": None, "kind": None, "year": None})["score_permille"])

    def test_percentiles_are_bounded_and_unknown_is_absent(self):
        ds, an = synthetic_analysis()
        for r in an["competitions"]:
            for k, v in r["triage"].items():
                self.assertTrue(v is None or 0 <= v <= 1000, (r["id"], k, v))
            if not r["teams"]:
                self.assertIsNone(r["triage"]["room"])

    def test_reference_score_is_a_weighted_mean_over_known_components(self):
        comp = {"room": 800, "prize": None, "material": 400, "floor_edge": None, "compute_ease": 600, "recency": None, "metric_known": 1000}
        s = triage.reference_score(comp, {"room": 3, "prize": 2, "material": 1, "floor_edge": 2, "compute_ease": 0, "recency": 1, "metric_known": 1})
        self.assertEqual(s["score_permille"], (3 * 800 + 1 * 400 + 0 * 600 + 1 * 1000) // (3 + 1 + 0 + 1))
        self.assertEqual(s["coverage_permille"], (3 + 1 + 0 + 1) * 1000 // 10)
        self.assertIsNone(triage.reference_score({k: None for k in comp})["score_permille"])

    def test_room_ranks_small_crowds_higher(self):
        rows = [{"id": i, "teams": t, "prize_usd": 0, "solutions_n": 1, "year": 2020, "primary": "cv", "metric_raw": "x", "metric": None}
                for i, t in ((1, 10), (2, 100), (3, 1000))]
        ex = {r["id"]: {"score_permille": 500} for r in rows}
        c = triage.components(rows, ex)
        self.assertGreater(c[1]["room"], c[2]["room"])
        self.assertGreater(c[2]["room"], c[3]["room"])


class TestInsightsAndLookExample(unittest.TestCase):
    def test_eras_partition_the_dated_rows(self):
        ds, an = synthetic_analysis()
        I = an["insights"]
        dated = sum(1 for r in an["competitions"] if r["year"] is not None)
        self.assertEqual(sum(e["n"] for e in I["eras"]), dated)
        self.assertEqual(sum(y["n"] for y in I["by_year"]), dated)
        for e in I["eras"]:
            self.assertEqual(e["placed"] + e["unplaced"], e["n"])
            if e["placed"]:                                                 # each share is rounded on its own, so the sum may be off by a few
                self.assertLessEqual(abs(sum(e["domain_share_permille"].values()) - 1000), len(e["domain_share_permille"]))

    def test_takeaway_numbers_appear_in_the_sentence(self):
        _ds, an = synthetic_analysis(seed=4, n=300)
        for t in an["insights"]["takeaways"]:
            if t["id"] == "prize-top10":
                self.assertIn(f"{t['numbers']['share'] / 10:.1f}%", t["text"])

    def test_look_pair_counts_add_up(self):
        _ds, an = synthetic_analysis(seed=5, n=400)
        ran = [l for l in an["looks"]["looks"] if l["ran"]]
        self.assertTrue(ran)
        for l in ran:
            self.assertEqual(l["pairs"], l["n_a"] * l["n_b"])
            self.assertLessEqual(l["a_higher_pairs"] + l["b_higher_pairs"], l["pairs"])
            self.assertEqual((l["a_higher_pairs"] - l["b_higher_pairs"]) * 1000 // l["pairs"] if l["delta_permille"] >= 0
                             else -((l["b_higher_pairs"] - l["a_higher_pairs"]) * 1000 // l["pairs"]), l["delta_permille"])

    def test_page_embeds_the_guide_and_stays_two_scripts(self):
        ds, an = synthetic_analysis()
        html = page.build(ds, an)
        self.assertEqual(html.count("</script>"), 2)
        for needle in ('"guide":', '"insights":', '"triage_model":', "winners-curse", "function trScore"):
            self.assertIn(needle, html)


if __name__ == "__main__":
    unittest.main()
