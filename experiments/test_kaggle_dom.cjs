// DOM test of the Kaggle dashboard: node experiments/test_kaggle_dom.cjs out/index.html [triage_ref.json]  (needs jsdom: NODE_PATH=.../node_modules)
// With a reference file from experiments/dump_triage_ref.py, also pins the dashboard's triage score to the Python reference.
const fs = require("fs");
const { JSDOM } = require("jsdom");
const file = process.argv[2];
const errors = [];
const dom = new JSDOM(fs.readFileSync(file, "utf8"), { runScripts: "dangerously", pretendToBeVisual: true,
  beforeParse(w) { w.addEventListener("error", e => errors.push(String(e.error || e.message))); } });
const w = dom.window, d = w.document;
const ok = (c, m) => { if (!c) { console.error("FAIL:", m); process.exit(1); } };
ok(errors.length === 0, "script errors on load: " + errors.join("; "));
const rows0 = d.querySelectorAll("#tbl tr.r").length;
ok(rows0 > 50, "table renders rows: " + rows0);
d.querySelector("#kinds .pill").click();
const rows1 = d.querySelectorAll("#tbl tr.r").length;
ok(rows1 > 0 && rows1 < rows0, `kind filter narrows ${rows0} -> ${rows1}`);
d.querySelector("#kinds .pill.on").click();
d.querySelector('nav button[data-t="map"]').click();
const circles = d.querySelectorAll("#map circle").length;
ok(circles > 20, "map plots circles: " + circles);
d.querySelector("#map circle").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
ok(d.getElementById("detail").style.display === "block" && /Playbook/.test(d.getElementById("detail").innerHTML), "detail panel opens with playbook");
d.querySelector('nav button[data-t="looks"]').click();
ok(d.querySelectorAll("#t-looks tr").length >= 9, "looks table has 8 rows + header");
d.querySelector('nav button[data-t="auto"]').click();
d.getElementById("gh").value = "10"; d.getElementById("gr").value = "2";
d.getElementById("t-auto").dispatchEvent(new w.Event("input", { bubbles: true }));
ok(/\$20\.00/.test(d.getElementById("est").textContent), "calculator: 10 h x $2 = $20.00, got " + d.getElementById("est").textContent);

// ---- triage: parity with the Python reference, then weights move the ranking
if (process.argv[3]) {
  const ref = JSON.parse(fs.readFileSync(process.argv[3], "utf8")); let n = 0;
  for (const id of Object.keys(ref)) {
    const got = JSON.parse(w.eval(`JSON.stringify((()=>{const r=D.competitions.find(x=>x.id===${id});return trScore(r)})())`));
    ok(got.s === ref[id].score_permille && got.cov === ref[id].coverage_permille, `triage parity for ${id}: js ${JSON.stringify(got)} vs python ${JSON.stringify(ref[id])}`); n++;
  }
  console.log(`ok: triage parity on ${n} competitions`);
}
d.querySelector('nav button[data-t="triage"]').click();
ok(d.querySelectorAll("#trl tr.r").length === 30, "triage lists 30 rows");
d.querySelectorAll("#tw input[data-w]").forEach(i => { i.value = i.dataset.w === "room" ? "5" : "0"; i.dispatchEvent(new w.Event("input", { bubbles: true })); });
d.getElementById("td").click();   // include competitions without listed write-ups
const topId = +d.querySelector("#trl tr.r").dataset.i;
const maxRoom = +w.eval("Math.max(...D.competitions.map(r=>r.triage.room==null?-1:r.triage.room))");
const topRoom = +w.eval(`D.competitions.find(r=>r.id===${topId}).triage.room`);
ok(topRoom === maxRoom, `with only the room weight on, the top row has the highest room (${topRoom} vs ${maxRoom})`);
d.querySelector("[data-fd]").click();
ok(d.querySelectorAll("#trl tr.r").length > 0, "domain fit pill keeps the list");
d.querySelector("#trl tr.r").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
ok(/AutoML-floor exposure/.test(d.getElementById("detail").innerHTML) && /Triage components/.test(d.getElementById("detail").innerHTML), "detail shows exposure and triage components");
// ---- trends
d.querySelector('nav button[data-t="trends"]').click();
ok(d.querySelectorAll("#t-trends svg rect").length > 30, "trends draws bars");
ok(d.querySelectorAll("#t-trends li").length >= 3, "trends lists computed takeaways");
const nd = +w.eval("Object.keys(D.domains.counts).filter(k=>k!=='unknown').length");
ok(nd > 0 && d.querySelectorAll("#t-trends .grid8 svg").length === nd, "one small multiple per placed domain: " + nd);
// ---- field guide
d.querySelector('nav button[data-t="guide"]').click();
const g0 = d.querySelectorAll("#gbody details").length;
ok(g0 >= 20, "guide lists entries: " + g0);
ok(d.querySelectorAll("#gbody table tr").length > 25, "guide renders the metric table and demos");
const q = d.getElementById("gq"); q.value = "winner"; q.dispatchEvent(new w.Event("input", { bubbles: true }));
const g1 = d.querySelectorAll("#gbody details").length;
ok(g1 >= 1 && g1 < g0, `guide search narrows ${g0} -> ${g1}`);
// ---- looks: the worked example
d.querySelector('nav button[data-t="looks"]').click();
ok(/Cliff/.test(d.getElementById("t-looks").innerHTML) && /How to read one look/.test(d.getElementById("t-looks").innerHTML), "looks tab carries the worked example");
// titles are data: an injected title must not become markup
ok(!d.querySelector("#tbl script"), "no script injected through data");
ok(errors.length === 0, "script errors: " + errors.join("; "));
console.log(`ok: ${rows0} rows, ${circles} map points, filter ${rows0}->${rows1}, calculator`);
