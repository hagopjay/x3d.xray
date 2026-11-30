"""One self-contained HTML dashboard (no build step, no network): explore, value map, looks, claims, AutoML and agents, ledger."""
from __future__ import annotations

import json

from . import guide as guide_mod, planner, playbook
from .page_js import EXTRA_JS

TEMPLATE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title><style>
:root{--bg:#0b141c;--panel:#111e29;--ink:#dce8ef;--dim:#8fa3b1;--line:#22364a;--acc:#f0b443}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,sans-serif}
header{padding:14px 20px;border-bottom:1px solid var(--line)}h1{margin:0;font-size:19px}h2{font-size:15px;margin:18px 0 6px}
.sub{color:var(--dim);font-size:12px;margin-top:3px}.warn{background:#3a2a10;color:#ffd89a;padding:6px 20px;font-size:12px}
nav{display:flex;gap:4px;padding:8px 20px;border-bottom:1px solid var(--line);flex-wrap:wrap}
nav button,.pill{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:14px;padding:4px 11px;cursor:pointer;font-size:12px}
nav button.on,.pill.on{background:var(--acc);color:#111;border-color:var(--acc)}main{padding:14px 20px;max-width:1280px;margin:auto}
.tab{display:none}.tab.on{display:block}.row{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}
table{width:100%;border-collapse:collapse;font-size:12.5px}th,td{padding:4px 6px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{cursor:pointer;color:var(--dim);position:sticky;top:0;background:var(--bg)}tr.r:hover{background:var(--panel);cursor:pointer}
.num{text-align:right;font-variant-numeric:tabular-nums}.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px}
input,select{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:4px 7px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:8px 0}
.g-confirmed{color:#5cc28a}.g-likely{color:#e6c75a}.g-suspected{color:#e8875a}.g-none{color:var(--dim)}
.tag{font-size:11px;border:1px solid var(--line);border-radius:4px;padding:0 5px;margin-right:4px;color:var(--dim)}
#detail{position:fixed;right:0;top:0;bottom:0;width:min(440px,100%);background:var(--panel);border-left:1px solid var(--line);padding:16px;overflow:auto;display:none;z-index:5}
#tip{position:fixed;pointer-events:none;background:#000c;padding:5px 8px;border-radius:5px;font-size:12px;display:none;z-index:6;max-width:300px}
a{color:#7fc4e8}svg text{fill:var(--dim);font-size:10px}.small{font-size:12px;color:var(--dim)}
details{border:1px solid var(--line);border-radius:8px;margin:6px 0;background:var(--panel)}summary{cursor:pointer;padding:8px 12px;font-weight:600}
details>div{padding:2px 14px 12px}.bk{display:inline-block;width:46px;height:7px;background:#1a2c3c;border-radius:2px;margin-right:3px;vertical-align:middle;position:relative}
.bk i{position:absolute;left:0;top:0;bottom:0;background:var(--acc);border-radius:2px}.bk.u{background:none;border:1px dashed var(--line)}
.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;margin:4px 0}.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px}
.demo{border-left:3px solid var(--acc);padding-left:10px;margin:8px 0}.hm td{text-align:center}.mono{font-family:ui-monospace,monospace}
.grid8{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}input[type=range]{width:110px;vertical-align:middle}
</style></head><body>
<header><h1>__TITLE__</h1><div class="sub" id="src"></div></header><div id="syn"></div>
<nav id="nav"></nav><main>
<section class="tab" id="t-explore"><div class="row" id="kinds"></div><div class="row" id="doms"></div>
<div class="row"><input id="q" placeholder="search title, description, metric" size="34"><span class="small" id="count"></span></div>
<div style="max-height:70vh;overflow:auto"><table id="tbl"></table></div></section>
<section class="tab" id="t-map"><div class="small">x: teams (log) · y: cash prize (log; no-cash on the shelf) · size: listed write-ups · colour: domain. Quadrants split at the medians of what is plotted. Filters on the Explore tab apply here.</div>
<svg id="map" viewBox="0 0 900 520" width="100%"></svg><div id="mapnote" class="small"></div></section>
<section class="tab" id="t-triage"></section><section class="tab" id="t-trends"></section><section class="tab" id="t-guide"></section>
<section class="tab" id="t-looks"></section><section class="tab" id="t-claims"></section>
<section class="tab" id="t-auto"></section><section class="tab" id="t-ledger"></section></main>
<div id="detail"></div><div id="tip"></div>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const PAL=D.domains.palette,fmt=n=>n==null?'unknown':Number(n).toLocaleString('en-US');
const usd=r=>r.prize_usd==null?'unknown':r.prize_usd>0?'$'+fmt(r.prize_usd):(r.prize_type||'none');
const S={kind:null,dom:null,q:'',sort:'id',dir:-1};
$('src').textContent=D.source.file+' · '+D.ledger.n+' competitions · sha256 '+D.source.sha256.slice(0,12)+' · built by x3dray kaggle';
if(D.source.synthetic)$('syn').innerHTML='<div class="warn">SYNTHETIC DATA: generated by a seeded fixture for tests and demos. Nothing here is a Kaggle fact.</div>';
const TABS=[['explore','Explore'],['triage','Triage'],['map','Value map'],['trends','Trends'],['guide','Field guide'],['looks','Declared looks'],['claims','Claims ledger'],['auto','AutoML & agents'],['ledger','Data ledger']];
$('nav').innerHTML=TABS.map(t=>'<button data-t="'+t[0]+'">'+t[1]+'</button>').join('');
function tab(n){document.querySelectorAll('.tab').forEach(e=>e.classList.toggle('on',e.id==='t-'+n));document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.t===n));if(n==='map')drawMap();}
$('nav').onclick=e=>{if(e.target.dataset.t)tab(e.target.dataset.t)};
const kinds=[...new Set(D.competitions.map(r=>r.kind))].sort();
function pills(){ $('kinds').innerHTML='<span class="small">kind</span>'+kinds.map(k=>'<span class="pill'+(S.kind===k?' on':'')+'" data-k="'+esc(k)+'">'+esc(k)+'</span>').join('');
 const dk=Object.keys(D.domains.counts);$('doms').innerHTML='<span class="small">domain</span>'+dk.map(k=>'<span class="pill'+(S.dom===k?' on':'')+'" data-d="'+k+'"><span class="dot" style="background:'+(PAL[k]||PAL.unknown).color+'"></span>'+esc((PAL[k]||PAL.unknown).name)+' '+D.domains.counts[k]+'</span>').join('');}
$('kinds').onclick=e=>{const k=e.target.closest('[data-k]');if(k){S.kind=S.kind===k.dataset.k?null:k.dataset.k;render()}};
$('doms').onclick=e=>{const k=e.target.closest('[data-d]');if(k){S.dom=S.dom===k.dataset.d?null:k.dataset.d;render()}};
$('q').oninput=e=>{S.q=e.target.value.toLowerCase();render()};
function rows(){return D.competitions.filter(r=>(!S.kind||r.kind===S.kind)&&(!S.dom||r.primary===S.dom)&&(!S.q||(r.title+' '+r.desc+' '+(r.metric_raw||'')).toLowerCase().includes(S.q)));}
const COLS=[['id','#'],['title','Title'],['kind','Kind'],['year','Year'],['teams','Teams'],['prize_usd','Cash prize'],['primary','Domain'],['metric_raw','Metric'],['solutions_n','Write-ups']];
function render(){pills();const R=rows().slice().sort((a,b)=>{const x=a[S.sort],y=b[S.sort];if(x==null&&y==null)return 0;if(x==null)return 1;if(y==null)return -1;return (x>y?1:x<y?-1:0)*S.dir});
 $('count').textContent=R.length+' of '+D.competitions.length;
 $('tbl').innerHTML='<tr>'+COLS.map(c=>'<th data-s="'+c[0]+'">'+c[1]+(S.sort===c[0]?(S.dir>0?' ▲':' ▼'):'')+'</th>').join('')+'</tr>'+R.slice(0,400).map(r=>'<tr class="r" data-i="'+r.id+'"><td>'+r.id+'</td><td>'+esc(r.title)+'<div class="small">'+esc(r.desc)+'</div></td><td>'+esc(r.kind)+'</td><td>'+r.year+'</td><td class="num">'+fmt(r.teams)+'</td><td class="num">'+usd(r)+'</td><td><span class="dot" style="background:'+(PAL[r.primary]||PAL.unknown).color+'"></span>'+esc((PAL[r.primary]||PAL.unknown).name)+'</td><td>'+esc(r.metric_raw||'unknown')+'</td><td class="num">'+(r.solutions_n==null?'unknown':r.solutions_n)+'</td></tr>').join('')+(R.length>400?'<tr><td colspan="9" class="small">first 400 shown: narrow the filters</td></tr>':'');
 if($('t-map').classList.contains('on'))drawMap();}
$('tbl').onclick=e=>{const th=e.target.closest('th');if(th){const s=th.dataset.s;S.dir=S.sort===s?-S.dir:-1;S.sort=s;render();return}const tr=e.target.closest('tr.r');if(tr)detail(+tr.dataset.i)};
function detail(id){const r=D.competitions.find(x=>x.id===id);if(!r)return;const q=D.value_map.quadrant[id];
 const cx=D.metrics.codex.find(c=>c.key===r.metric);const ev=(r.domain_evidence||[]).map(e=>esc(e.term)+' ('+e.field+')').join(', ');
 $('detail').style.display='block';$('detail').innerHTML='<div style="float:right;cursor:pointer" id="x">✕</div><h2>'+esc(r.title)+'</h2><div class="small">'+esc(r.desc)+'</div>'
 +'<p><span class="tag">'+esc(r.kind)+'</span><span class="tag">'+r.year+'</span>'+(q?'<span class="tag">'+q.replace('_',' ')+'</span>':'')+(r.done?'':'<span class="tag">not finished</span>')+'</p>'
 +'<p>Teams: <b>'+fmt(r.teams)+'</b> · cash prize: <b>'+usd(r)+'</b> · '+(r.per_team_usd!=null?'$'+fmt(r.per_team_usd)+' per team (a crowd signal, not a payout)':'')+'</p>'
 +'<p>Domain: <b>'+esc((PAL[r.primary]||PAL.unknown).name)+'</b>'+(r.domains.length>1?' (also '+r.domains.slice(1).map(d=>esc(PAL[d].name)).join(', ')+')':'')+'<div class="small">'+(ev?'evidence: '+ev:'no word in the title, description, metric or slug earned a label')+'</div></p>'
 +'<p>Metric: <b>'+esc(r.metric_raw||'unknown')+'</b>'+(cx?' → <b>'+cx.key+'</b>, '+(cx.direction==='max'?'higher':'lower')+' is better':'')+'</p>'
 +exposureBlock(r)+triageBlock(r)
 +'<h2>Playbook <span class="tag">lore, not measured here</span></h2><ul>'+(r.advice||[]).map(a=>'<li>'+esc(a)+'</li>').join('')+'</ul>'
 +'<p><a target="_blank" rel="noopener" href="'+esc(r.link)+'">Open on Kaggle</a> · write-ups listed: '+(r.solutions_n==null?'unknown':r.solutions_n)+(r.top3_listed?' ('+r.top3_listed+' from the top 3)':'')+'</p>';
 $('x').onclick=()=>$('detail').style.display='none';}
function drawMap(){const R=rows().filter(r=>D.value_map.quadrant[r.id]);const W=900,H=520,m={l:60,r:20,t:14,b:40};
 const cash=D.competitions.filter(r=>r.prize_usd>0).map(r=>r.prize_usd),lo=Math.log10(Math.min(...cash)),hi=Math.log10(Math.max(...cash)),shelf=lo-0.7;
 const X=t=>m.l+(Math.log10(t)-1)/(4.3-1)*(W-m.l-m.r),Y=p=>H-m.b-((p>0?Math.log10(p):shelf)-shelf)/(hi+0.2-shelf)*(H-m.t-m.b);
 let s='<rect width="900" height="520" fill="#0b141c"/>';
 [10,100,1000,10000].forEach(t=>s+='<line x1="'+X(t)+'" x2="'+X(t)+'" y1="'+m.t+'" y2="'+(H-m.b)+'" stroke="#1a2c3c"/><text x="'+X(t)+'" y="'+(H-m.b+14)+'" text-anchor="middle">'+fmt(t)+'</text>');
 [1e3,1e4,1e5,1e6].forEach(p=>s+='<line y1="'+Y(p)+'" y2="'+Y(p)+'" x1="'+m.l+'" x2="'+(W-m.r)+'" stroke="#1a2c3c"/><text x="'+(m.l-6)+'" y="'+(Y(p)+3)+'" text-anchor="end">$'+fmt(p)+'</text>');
 s+='<text x="'+(m.l-6)+'" y="'+(Y(0)+3)+'" text-anchor="end">no cash</text>';
 const vm=D.value_map;if(vm.median_teams)s+='<line x1="'+X(vm.median_teams)+'" x2="'+X(vm.median_teams)+'" y1="'+m.t+'" y2="'+(H-m.b)+'" stroke="#f0b443" stroke-dasharray="4"/>';
 if(vm.median_cash_prize)s+='<line y1="'+Y(vm.median_cash_prize)+'" y2="'+Y(vm.median_cash_prize)+'" x1="'+m.l+'" x2="'+(W-m.r)+'" stroke="#f0b443" stroke-dasharray="4"/>';
 s+='<text x="'+(m.l+6)+'" y="'+(m.t+12)+'" style="fill:#f0b443">hidden gems</text><text x="'+(W-m.r-6)+'" y="'+(m.t+12)+'" text-anchor="end" style="fill:#f0b443">gold rush</text><text x="'+(m.l+6)+'" y="'+(H-m.b-6)+'" style="fill:#f0b443">niche</text><text x="'+(W-m.r-6)+'" y="'+(H-m.b-6)+'" text-anchor="end" style="fill:#f0b443">community</text>';
 const jit=id=>((id*2654435761>>>0)%1000)/1000-0.5;
 R.forEach(r=>{const rad=r.solutions_n==null?3:3+Math.sqrt(r.solutions_n)*1.1,c=(PAL[r.primary]||PAL.unknown).color;
  s+='<circle data-i="'+r.id+'" cx="'+(X(r.teams)+jit(r.id)*3)+'" cy="'+(Y(r.prize_usd)+(r.prize_usd===0?jit(r.id+7)*14:0))+'" r="'+rad+'" fill="'+c+'" fill-opacity="'+(r.solutions_n==null?0.3:0.65)+'" stroke="'+c+'"/>'});
 $('map').innerHTML=s;$('mapnote').textContent='Eight domain colours are more than colour alone can carry: use the domain filter and hover to tell them apart. '+R.length+' plotted. Not plotted: '+vm.unplotted.teams_unknown+' with unknown teams, '+vm.unplotted.prize_unknown+' with unknown prize. '+vm.warning;}
$('map').onmousemove=e=>{const c=e.target.closest('circle');const t=$('tip');if(!c){t.style.display='none';return}const r=D.competitions.find(x=>x.id==c.dataset.i);t.style.display='block';t.style.left=e.clientX+12+'px';t.style.top=e.clientY+12+'px';t.innerHTML='<b>'+esc(r.title)+'</b><br>'+esc(r.kind)+' '+r.year+'<br>teams '+fmt(r.teams)+' · '+usd(r)+'<br>write-ups '+(r.solutions_n==null?'unknown':r.solutions_n)};
$('map').onclick=e=>{const c=e.target.closest('circle');if(c)detail(+c.dataset.i)};
function looks(){const L=D.looks;$('t-looks').innerHTML=lookExample()+'<p class="small">A fixed family of '+L.m+' looks, declared before the data was read (manifest '+L.manifest_sha256.slice(0,12)+'). Cliff delta in permille; permutation p; Benjamini-Hochberg q over all '+L.m+'. '+esc(L.grades_are)+'.</p><table><tr><th>look</th><th>n</th><th>delta</th><th>p</th><th>q</th><th>grade</th><th>why</th></tr>'+L.looks.map(l=>'<tr><td>'+esc(l.id)+'<div class="small">'+esc(l.note)+'</div></td><td class="num">'+l.n_a+' / '+l.n_b+'</td><td class="num">'+(l.ran?l.delta_permille:'–')+'</td><td class="num">'+l.p+'</td><td class="num">'+(l.q||'–')+'</td><td class="g-'+l.grade+'"><b>'+l.grade+'</b><div class="small">'+esc(l.say_at_most)+'</div></td><td class="small">'+esc(l.reason)+'</td></tr>').join('')+'</table>';}
function claims(){$('t-claims').innerHTML='<p class="small">Claims from the blueprint, each either counted here or declared with the test that would settle it. The blueprint\'s own figures (such as "87% of winners ensemble") were illustrative, never counted.</p>'+D.claims.map(c=>'<div class="card"><span class="tag">'+c.status+'</span><span class="tag">'+c.basis+'</span><b>'+esc(c.claim)+'</b>'+(c.numbers?'<pre class="small" style="white-space:pre-wrap">'+esc(JSON.stringify(c.numbers))+'</pre>':'')+(c.needs?'<div class="small">needs: '+esc(c.needs)+' · test: '+esc(c.declared_test)+'</div>':'')+(c.limits?'<div class="small">limits: '+esc(c.limits.join('; '))+'</div>':'')+'</div>').join('');}
function auto(){const A=D.automl;$('t-auto').innerHTML='<p class="small">What was read on the dates given. Each claim is the cited page\'s, with its caveat. In the listing here, write-up titles mention AutoML '+D.techniques.counts.automl+' times and agents '+D.techniques.counts.agent+' times out of '+D.techniques.denominator+' titled write-ups: a floor, because titles under-report.</p>'
 +A.evidence.map(e=>'<div class="card"><b>'+esc(e.claim)+'</b><div class="small">'+esc(e.who)+' · read '+e.read+' · <a target="_blank" rel="noopener" href="'+esc(e.url)+'">source</a><br>caveat: '+esc(e.caveat)+'</div></div>').join('')
 +'<h2>Cost calculator <span class="tag">calc</span></h2><div class="card"><div class="row"><label>GPU hours <input id="gh" type="number" value="40" min="0" style="width:80px"></label><label>$ / GPU-hour <input id="gr" type="number" step="0.01" value="0.42" style="width:80px"></label><select id="gp"><option value="">presets</option>'+A.gpu.map(g=>'<option value="'+g[1]+'">'+esc(g[0])+' ('+g[2]+', '+g[3]+')</option>').join('')+'</select></div>'
 +'<div class="row"><label>LLM input Mtok <input id="li" type="number" value="0" min="0" style="width:80px"></label><label>$/Mtok in <input id="lpi" type="number" step="0.01" value="0" style="width:70px"></label><label>output Mtok <input id="lo" type="number" value="0" min="0" style="width:80px"></label><label>$/Mtok out <input id="lpo" type="number" step="0.01" value="0" style="width:70px"></label><label>attempts <input id="at" type="number" value="1" min="1" style="width:55px"></label></div>'
 +'<div class="row"><label>your hours <input id="hh" type="number" value="0" min="0" style="width:70px"></label><label>$ / hour <input id="hr" type="number" value="0" min="0" style="width:70px"></label></div><div id="est"></div>'
 +'<div class="small">Token prices are inputs: use your provider\'s current rate card. Directional agent-harness figures seen: '+A.llm.map(l=>esc(l[0])+' ≈ $'+l[1]+' ('+esc(l[2])+', '+l[3]+')').join('; ')+'.</div></div>';
 const upd=()=>{const v=id=>+$(id).value||0,a=Math.max(1,v('at'));const g=v('gh')*v('gr')*a,l=(v('li')*v('lpi')+v('lo')*v('lpo'))*a,h=v('hh')*v('hr');$('est').innerHTML='GPU <b>$'+g.toFixed(2)+'</b> + LLM <b>$'+l.toFixed(2)+'</b> + your time <b>$'+h.toFixed(2)+'</b> = <b>$'+(g+l+h).toFixed(2)+'</b>'};
 $('t-auto').oninput=e=>{if(e.target.id==='gp'&&e.target.value)$('gr').value=e.target.value;upd()};upd();}
function ledger(){const L=D.ledger;$('t-ledger').innerHTML='<div class="card"><b>Known / unknown per field</b><pre class="small">'+esc(JSON.stringify({known:L.known,unknown:L.unknown,prize_types:L.prize_types,kinds:L.kinds},null,1))+'</pre></div><div class="card"><b>Limits</b><ul>'+L.limits.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul></div><div class="card"><b>Metrics</b> resolved '+D.metrics.resolved+', unusable '+D.metrics.unusable+'. Unplaced (top):<pre class="small">'+esc(JSON.stringify(D.metrics.unresolved,null,0).slice(0,1500))+'</pre></div><div class="card"><b>Data problems ('+L.problems.length+')</b><pre class="small" style="max-height:240px;overflow:auto">'+esc(L.problems.join('\n'))+'</pre></div>';}
__EXTRA_JS__
render();looks();claims();auto();ledger();triage();trends();guide();tab('explore');
</script></body></html>"""

FIELDS = ["exposure", "triage", "id", "title", "desc", "kind", "year", "done", "teams", "prize_usd", "prize_type", "primary", "domains", "domain_evidence", "metric_raw", "metric",
          "solutions_n", "top3_listed", "per_team_usd", "link"]


def build(ds: dict, an: dict, title: str = "Kaggle competition intelligence") -> str:
    comps = []
    for r in an["competitions"]:
        c = {k: r[k] for k in FIELDS}
        c["domain_evidence"] = r["domain_evidence"][:4]
        c["advice"] = playbook.advise(r)
        comps.append(c)
    data = {"source": ds["source"], "ledger": ds["ledger"], "competitions": comps, "value_map": an["value_map"], "looks": an["looks"],
            "claims": an["claims"], "domains": an["domains"], "techniques": {"counts": {k: an["techniques"]["counts"][k] for k in ("automl", "agent")}, "denominator": an["techniques"]["denominator"]},
            "metrics": {"resolved": an["metrics"]["resolved"], "unusable": an["metrics"]["unusable"], "unresolved": an["metrics"]["unresolved"], "codex": an["metrics"]["codex"]},
            "automl": {"evidence": planner.EVIDENCE, "gpu": planner.GPU_RATES, "llm": planner.LLM_PRESETS},
            "guide": guide_mod.build(), "insights": an["insights"], "exposure_model": an["exposure_model"], "triage_model": an["triage_model"]}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return TEMPLATE.replace("__EXTRA_JS__", EXTRA_JS).replace("__TITLE__", title).replace("__DATA__", blob)


WORLD = """<!doctype html><html><head><meta charset="utf-8"><title>Kaggle value map, 3D</title>
<script src="__XITE__"></script><style>html,body{margin:0;height:100%;background:#0b141c}x3d-canvas{width:100%;height:100%;display:block}
#h{position:fixed;left:10px;top:8px;color:#dce8ef;font:12px system-ui;background:#000a;padding:6px 9px;border-radius:5px}</style></head>
<body><div id="h">x: teams (log) · y: cash prize (log) · z: year (recedes) · drag to orbit, wheel to zoom · serve over http, e.g. python3 -m http.server</div>
<x3d-canvas src="kaggle.x3d"></x3d-canvas></body></html>"""
