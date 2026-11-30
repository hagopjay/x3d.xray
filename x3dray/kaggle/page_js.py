"""Dashboard script for the Triage, Trends, Field guide tabs, the detail-panel blocks and the worked look example (kept apart from page.py)."""

EXTRA_JS = r"""
// ---------- shared helpers
const KC={Featured:'#338ced',Research:'#e76624',Playground:'#00a888',Other:'#7f8c97'};
const pm=n=>n==null?'unknown':(n/10).toFixed(1)+'%';
function bar(v){return v==null?'<span class="bk u" title="unknown: left out of the mean"></span>':'<span class="bk" title="'+(v/10).toFixed(0)+'/100"><i style="width:'+(v/10)+'%"></i></span>'}
function exposureBlock(r){const e=r.exposure;if(!e)return '';const M=D.exposure_model;
 const parts=M.traits.map(t=>{const v=e.traits[t.id];return '<li>'+esc(t.id)+' (weight '+t.weight+'): '+(v==null?'unknown, left out':(v/10)+'/100')+' <span class="small">'+esc(t.reason)+'</span></li>'}).join('');
 return '<h2>AutoML-floor exposure <span class="tag">proxy</span></h2><p>'+(e.score_permille==null?'unknown':'<b>'+e.band+'</b> ('+(e.score_permille/10).toFixed(0)+'/100)')+' · readable weight '+pm(e.coverage_permille)+'</p><ul class="small">'+parts+'</ul><div class="small">'+esc(M.warning)+'</div>';}
function triageBlock(r){const T=D.triage_model;const sc=trScore(r);
 return '<h2>Triage components</h2><p class="small">Your current weights give '+(sc.s==null?'unknown':'<b>'+(sc.s/10).toFixed(0)+'/100</b>')+' with '+pm(sc.cov)+' of the weight readable.</p>'+T.components.map(c=>'<div class="small">'+bar(r.triage[c.id])+esc(c.label)+' · weight '+W[c.id]+(r.triage[c.id]==null?' · unknown':'')+'</div>').join('');}

// ---------- triage
const TR=D.triage_model,W={};TR.components.forEach(c=>W[c.id]=c.weight);W.fit=3;
const TS={kind:'',fit:new Set(),minCov:700,doneOnly:true};
function trScore(r){let num=0,den=0,tot=0;TR.components.forEach(c=>{const v=r.triage[c.id];tot+=W[c.id];if(v!=null){num+=W[c.id]*v;den+=W[c.id]}});
 if(TS.fit.size){const v=TS.fit.has(r.primary)?1000:0;tot+=W.fit;num+=W.fit*v;den+=W.fit}
 return {s:den?Math.floor(num/den):null,cov:tot?Math.floor(den*1000/tot):0}}
function triage(){const el=$('t-triage');
 const doms=Object.keys(D.domains.counts).filter(k=>k!=='unknown');
 el.innerHTML='<p class="small">Which <b>past</b> competitions are worth practising on or studying, given your priorities. '+esc(TR.rule)+' '+esc(TR.warning)+' Rows with little readable data are hidden by default because leaving unknowns out of the mean flatters them.</p><div class="card"><div class="row" id="tw">'+TR.components.map(c=>'<label title="'+esc(c.why)+'">'+esc(c.label)+' <span class="tag">'+c.basis+'</span> <input type="range" min="0" max="5" value="'+W[c.id]+'" data-w="'+c.id+'"> <b id="wv-'+c.id+'">'+W[c.id]+'</b></label>').join('')+'</div>'
 +'<div class="row"><span class="small">fit: domains you want</span>'+doms.map(k=>'<span class="pill" data-fd="'+k+'"><span class="dot" style="background:'+PAL[k].color+'"></span>'+esc(PAL[k].name)+'</span>').join('')+'<label>fit weight <input type="range" min="0" max="5" value="'+W.fit+'" data-w="fit"> <b id="wv-fit">'+W.fit+'</b></label></div>'
 +'<div class="row"><label>kind <select id="tk"><option value="">all</option>'+kinds.map(k=>'<option>'+esc(k)+'</option>').join('')+'</select></label><label>minimum readable weight <input type="range" min="0" max="1000" step="50" value="'+TS.minCov+'" id="tm"> <b id="tmv">'+(TS.minCov/10)+'%</b></label><label><input type="checkbox" id="td" checked> only competitions with write-ups listed</label><span class="small" id="trn"></span></div></div><div id="trl"></div>'
 +'<div class="small">Reading the bars: a full bar is high on that criterion, a dashed empty bar is unknown (left out of the mean, never counted as zero). <b>Readable weight</b> is the share of your weights that had data: a high score on little readable weight deserves less trust.</div>';
 el.oninput=e=>{const k=e.target.dataset.w;if(k){W[k]=+e.target.value;$('wv-'+k).textContent=W[k];trList()}if(e.target.id==='tk'){TS.kind=e.target.value;trList()}if(e.target.id==='tm'){TS.minCov=+e.target.value;$('tmv').textContent=(TS.minCov/10)+'%';trList()}if(e.target.id==='td'){TS.doneOnly=e.target.checked;trList()}};
 el.onclick=e=>{const f=e.target.closest('[data-fd]');if(f){const d=f.dataset.fd;TS.fit.has(d)?TS.fit.delete(d):TS.fit.add(d);f.classList.toggle('on');trList();return}const tr=e.target.closest('tr.r');if(tr)detail(+tr.dataset.i)};
 trList();}
function trList(){const R0=D.competitions.filter(r=>!TS.kind||r.kind===TS.kind).map(r=>({r,sc:trScore(r)})).filter(x=>x.sc.s!=null&&x.sc.cov>=TS.minCov&&(!TS.doneOnly||x.r.done)).sort((a,b)=>b.sc.s-a.sc.s||b.sc.cov-a.sc.cov||a.r.id-b.r.id);
 const R=R0.slice(0,30);
 $('trn').textContent=R0.length+' pass the filters; top '+R.length+' by your weights';
 $('trl').innerHTML='<table><tr><th>#</th><th>Competition</th><th>Score</th><th>Readable weight</th><th>'+TR.components.map(c=>esc(c.label.split(' (')[0])).join(' · ')+'</th></tr>'
  +R.map((x,i)=>'<tr class="r" data-i="'+x.r.id+'"><td>'+(i+1)+'</td><td>'+esc(x.r.title)+'<div class="small">'+esc(x.r.kind)+' · '+x.r.year+' · teams '+fmt(x.r.teams)+' · '+usd(x.r)+(x.r.done?'':' · not finished')+'</div></td><td class="num"><b>'+(x.sc.s/10).toFixed(0)+'</b></td><td class="num">'+pm(x.sc.cov)+'</td><td>'+TR.components.map(c=>bar(x.r.triage[c.id])).join('')+'</td></tr>').join('')+'</table>';}

// ---------- trends
function barsSvg(vals,labels,color,W0,H0,fmtv,ttl,fixedMax){const mx=fixedMax||Math.max(1,...vals.filter(v=>v!=null)),n=vals.length,bw=(W0-20)/n;let s='';
 vals.forEach((v,i)=>{if(v==null){s+='<text x="'+(10+i*bw+bw/2)+'" y="'+(H0-24)+'" text-anchor="middle">n/a</text>';}else{const h=(H0-40)*v/mx;s+='<rect x="'+(10+i*bw+2)+'" y="'+(H0-22-h)+'" width="'+(bw-4)+'" height="'+h+'" rx="3" fill="'+color+'"><title>'+esc(ttl(i,v))+'</title></rect><text x="'+(10+i*bw+bw/2)+'" y="'+(H0-26-h)+'" text-anchor="middle" style="fill:#dce8ef">'+fmtv(v)+'</text>'}
  s+='<text x="'+(10+i*bw+bw/2)+'" y="'+(H0-8)+'" text-anchor="middle">'+esc(labels[i])+'</text>'});return '<svg viewBox="0 0 '+W0+' '+H0+'" width="100%">'+s+'</svg>';}
function trends(){const I=D.insights,el=$('t-trends');
 const Y=I.by_year,W0=900,H0=250,bw=(W0-50)/Y.length,mx=Math.max(...Y.map(y=>y.n));let s='';
 [0,.5,1].forEach(f=>{const y=H0-30-(H0-50)*f;s+='<line x1="40" x2="'+(W0-4)+'" y1="'+y+'" y2="'+y+'" stroke="#1a2c3c"/><text x="34" y="'+(y+3)+'" text-anchor="end">'+Math.round(mx*f)+'</text>'});
 Y.forEach((y,i)=>{let base=H0-30;['Featured','Research','Playground','Other'].forEach(k=>{const v=y.kinds[k];if(!v)return;const h=(H0-50)*v/mx;base-=h;s+='<rect x="'+(44+i*bw+1)+'" y="'+base+'" width="'+(bw-3)+'" height="'+Math.max(0,h-2)+'" rx="2" fill="'+KC[k]+'"><title>'+y.year+' · '+k+': '+v+'</title></rect>'});s+='<text x="'+(44+i*bw+bw/2)+'" y="'+(H0-14)+'" text-anchor="middle">'+String(y.year).slice(2)+'</text>'});
 const E=I.eras,doms=Object.keys(D.domains.counts).filter(k=>k!=='unknown'),mxs=Math.max(1,...E.flatMap(e=>doms.map(d=>e.domain_share_permille[d]||0)));
 const multiples=doms.map(d=>'<div class="card"><b><span class="dot" style="background:'+PAL[d].color+'"></span>'+esc(PAL[d].name)+'</b>'+barsSvg(E.map(e=>e.placed?(e.domain_share_permille[d]||0):null),E.map(e=>e.era.replace(/20(\d\d)/g,'$1')),PAL[d].color,210,120,v=>(v/10).toFixed(0)+'%',(i,v)=>E[i].era+' · '+PAL[d].name+': '+pm(v)+' of '+E[i].placed+' placed',mxs)+'</div>').join('');
 const ft=E.map(e=>e.featured_median_teams);
 el.innerHTML='<p class="small">How the mix of listed competitions changed. Counts and shares only: no cause is claimed. '+I.limits.map(esc).join(' ')+'</p>'
 +'<h2>What the counts say <span class="tag">data</span></h2><ul>'+I.takeaways.map(t=>'<li>'+esc(t.text)+'</li>').join('')+'</ul>'
 +'<h2>Competitions per year, by kind</h2><div class="legend">'+Object.keys(KC).map(k=>'<span><span class="sw" style="background:'+KC[k]+'"></span>'+k+'</span>').join('')+'</div><svg viewBox="0 0 '+W0+' '+H0+'" width="100%">'+s+'</svg>'
 +'<h2>Domain share of placed competitions, by era</h2><div class="small">All panels share one vertical scale (the largest share shown), so bar heights compare across domains as well as across eras. Unplaced per era: '+E.map(e=>esc(e.era)+' '+e.unplaced+' of '+e.n).join(' · ')+'.</div><div class="grid8">'+multiples+'</div>'
 +'<h2>Median teams in Featured competitions, by era</h2><div style="max-width:520px">'+barsSvg(ft,E.map(e=>e.era),KC.Featured,520,200,v=>fmt(v),(i,v)=>E[i].era+': median '+fmt(v)+' teams over '+E[i].featured_teams_known+' competitions')+'</div>'
 +'<h2>The ten largest cash prizes</h2><table><tr><th>Competition</th><th>Year</th><th>Prize</th></tr>'+I.prize_top.top10.map(t=>'<tr class="r" data-i="'+t.id+'"><td>'+esc(t.title)+'</td><td>'+t.year+'</td><td class="num">$'+fmt(t.prize_usd)+'</td></tr>').join('')+'</table><div class="small">Together '+pm(I.prize_top.top10_share_permille)+' of all cash listed (nominal dollars).</div>'
 +'<details><summary>Table view of the charts above</summary><div><table><tr><th>Year</th><th>All</th><th>Featured</th><th>Research</th><th>Playground</th><th>Other</th><th>Median teams</th></tr>'+Y.map(y=>'<tr><td>'+y.year+'</td><td class="num">'+y.n+'</td><td class="num">'+y.kinds.Featured+'</td><td class="num">'+y.kinds.Research+'</td><td class="num">'+y.kinds.Playground+'</td><td class="num">'+y.kinds.Other+'</td><td class="num">'+fmt(y.median_teams)+'</td></tr>').join('')+'</table>'
 +'<table><tr><th>Era</th><th>n</th><th>placed</th>'+doms.map(d=>'<th>'+esc(PAL[d].name.split(' ')[0])+'</th>').join('')+'</tr>'+E.map(e=>'<tr><td>'+esc(e.era)+'</td><td class="num">'+e.n+'</td><td class="num">'+e.placed+'</td>'+doms.map(d=>'<td class="num">'+(e.placed?pm(e.domain_share_permille[d]||0):'–')+'</td>').join('')+'</tr>').join('')+'</table></div></details>';
 el.onclick=e=>{const tr=e.target.closest('tr.r');if(tr)detail(+tr.dataset.i)};}

// ---------- field guide
const G=D.guide,GS={sec:'',q:''};
function demoHtml(d){let t='';
 if(d.id==='logloss-cost')t='<table><tr><th>probability given to the true class</th><th>cost (nats)</th><th></th></tr>'+d.rows.map(r=>'<tr><td>'+r.p_true_class+'</td><td class="num">'+r.cost+'</td><td><span class="bk" style="width:160px"><i style="width:'+Math.min(100,r.cost/7*100)+'%"></i></span></td></tr>').join('')+'</table>';
 else if(d.id==='auc-rank-blend')t='<table><tr><th>scores used</th><th>AUC</th></tr>'+Object.keys(d.auc).map(k=>'<tr><td>'+esc(k.replace(/_/g,' '))+'</td><td class="num">'+d.auc[k]+'</td></tr>').join('')+'</table><div class="small">seed '+esc(d.seed)+', '+d.n+' rows</div>';
 else if(d.id==='blend-variance')t='<div class="small">'+esc(d.formula)+'. Share of one model\'s error variance that remains:</div><table class="hm"><tr><th>error correlation \\ models</th>'+d.ns.map(n=>'<th>'+n+'</th>').join('')+'</tr>'+d.rhos.map((r,i)=>'<tr><th>'+r+'</th>'+d.ns.map((n,j)=>{const v=d.matrix[i][j];return '<td style="background:rgba(240,180,67,'+(0.08+0.6*v)+')">'+v+'</td>'}).join('')+'</tr>').join('')+'</table>';
 else if(d.id==='winners-curse')t='<div class="small">'+esc(d.formula)+'</div><table><tr><th>experiments tried</th><th>expected best, in noise units</th><th></th></tr>'+Object.keys(d.values).map(k=>'<tr><td>'+k+'</td><td class="num">'+d.values[k]+'</td><td><span class="bk" style="width:160px"><i style="width:'+(d.values[k]/3.5*100)+'%"></i></span></td></tr>').join('')+'</table>';
 else if(d.id==='rmse-outlier')t='<table><tr><th>total taken by the single outlier</th><th></th></tr><tr><td>of squared error</td><td class="num">'+pm(d.shares.squared_error*1000)+'</td></tr><tr><td>of absolute error</td><td class="num">'+pm(d.shares.absolute_error*1000)+'</td></tr></table>';
 else if(d.id==='leaderboard-noise')t='<div class="small">'+esc(d.formula)+'</div><table><tr><th>rows</th><th>standard error</th><th>two standard errors</th></tr>'+d.rows.map(r=>'<tr><td class="num">'+fmt(r.rows)+'</td><td class="num">'+r.se_accuracy+'</td><td class="num">'+r.two_se+'</td></tr>').join('')+'</table>';
 return '<div class="demo"><b>Worked demonstration</b> <span class="tag">calc, toy data</span><p>'+esc(d.reading)+'</p>'+t+'<p><b>Heuristic.</b> '+esc(d.heuristic)+'</p><p class="small"><b>Does not show:</b> '+esc(d.does_not_show)+'</p></div>';}
function entryHtml(e){return '<details id="g-'+e.id+'"><summary>'+esc(e.title)+' <span class="tag">'+e.basis+'</span><span class="small"> '+esc(e.one_line)+'</span></summary><div><p><b>Why it works.</b> '+esc(e.mechanism)+'</p><b>Do</b><ul>'+e.do.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul><p><b>Fails when</b> '+esc(e.fails_when)+'</p><p><b>How you would know.</b> '+esc(e.check)+'</p>'+(e.demo?demoHtml(G.demos[e.demo]):'')+'</div></details>';}
function metricsHtml(q){const M=G.metrics.filter(m=>!q||JSON.stringify(m).toLowerCase().includes(q));if(!M.length)return '';
 return '<h2>Metrics: what each one rewards, punishes and tempts you into</h2><div style="overflow:auto"><table><tr><th>Metric</th><th>Better</th><th>Task</th><th>Rewards</th><th>Punishes</th><th>Usual pitfall</th><th>The trick</th><th>How to check</th></tr>'+M.map(m=>'<tr><td><b>'+esc(m.key)+'</b></td><td>'+(m.direction==='max'?'higher':'lower')+'</td><td>'+esc(m.task)+'</td><td>'+esc(m.rewards||'')+'</td><td>'+esc(m.punishes||'')+'</td><td>'+esc(m.pitfall||'')+'</td><td>'+esc(m.trick)+' <span class="small">train: '+esc(m.train_loss)+'</span></td><td>'+esc(m.check||'')+'</td></tr>').join('')+'</table></div>';}
function procHtml(q){return '<h2>Checklists</h2>'+G.procedures.filter(p=>!q||JSON.stringify(p).toLowerCase().includes(q)).map(p=>'<div class="card"><b>'+esc(p.title)+'</b> <span class="tag">'+p.basis+'</span><ol>'+p.steps.map(s=>'<li><label><input type="checkbox"> <b>'+esc(s.do)+'</b></label><div class="small">Why: '+esc(s.why)+' · Check: '+esc(s.check)+'</div></li>').join('')+'</ol></div>').join('');}
function guideBody(){const q=GS.q.trim().toLowerCase();let h='';
 G.sections.filter(s=>!GS.sec||GS.sec===s.id).forEach(s=>{const es=G.entries.filter(e=>e.section===s.id&&(!q||JSON.stringify(e).toLowerCase().includes(q)));
  if(s.id==='metric'){const mh=metricsHtml(q);if(es.length||mh)h+='<h2>'+esc(s.title)+'</h2><div class="small">'+esc(s.blurb)+'</div>'+es.map(entryHtml).join('')+mh}
  else if(es.length)h+='<h2>'+esc(s.title)+'</h2><div class="small">'+esc(s.blurb)+'</div>'+es.map(entryHtml).join('')});
 if(!GS.sec||GS.sec==='proc')h+=procHtml(q);
 $('gbody').innerHTML=h||'<p class="small">Nothing matches.</p>';}
function guide(){const el=$('t-guide');
 el.innerHTML='<p class="small">The concepts and heuristics behind the numbers. <b>lore</b> = practitioner knowledge written down once; <b>calc</b> = computed here on toy data, with what it does not show; <b>tool</b> = what this tool computes. '+'None of it is a measurement of Kaggle.</p><div class="row" id="gs"></div><div class="row"><input id="gq" placeholder="search the guide" size="30"></div><div id="gbody"></div>';
 const secs=[['','All']].concat(G.sections.map(s=>[s.id,s.title])).concat([['proc','Checklists']]);
 const pills=()=>$('gs').innerHTML=secs.map(s=>'<span class="pill'+(GS.sec===s[0]?' on':'')+'" data-gs="'+s[0]+'">'+esc(s[1])+'</span>').join('');
 pills();guideBody();
 $('gs').onclick=e=>{const p=e.target.closest('[data-gs]');if(p){GS.sec=p.dataset.gs;pills();guideBody()}};
 $('gq').oninput=e=>{GS.q=e.target.value;guideBody()};}

// ---------- worked example of one look
function lookExample(){const L=D.looks.looks.filter(l=>l.ran);if(!L.length)return '';const l=L.find(x=>x.grade==='confirmed')||L[0];
 const ck=Object.keys(l.checks).map(k=>esc(k.replace(/_/g,' '))+': '+(l.checks[k].ok===true?'held':l.checks[k].ok===false?'failed':'not available')).join('; ');
 const ties=l.pairs-l.a_higher_pairs-l.b_higher_pairs;
 return '<div class="card"><b>How to read one look, with a real example: '+esc(l.id)+'</b> <span class="tag">tool</span><ol class="small">'
 +'<li><b>Two groups.</b> A (<code>'+esc(l.a[0])+' is '+esc(l.a[1])+'</code>'+(l.population?', within <code>'+esc(l.population[0])+' is '+esc(l.population[1])+'</code>':'')+') has '+fmt(l.n_a)+' known values (median '+fmt(l.median_a)+'); B (<code>'+esc(l.b[0])+' is '+esc(l.b[1])+'</code>) has '+fmt(l.n_b)+' (median '+fmt(l.median_b)+'). Unknown values are dropped, not counted as zero ('+l.unknown_dropped.a+' and '+l.unknown_dropped.b+' dropped).</li>'
 +'<li><b>Compare every pair.</b> '+fmt(l.n_a)+' × '+fmt(l.n_b)+' = '+fmt(l.pairs)+' pairs. In '+fmt(l.a_higher_pairs)+' A is higher; in '+fmt(l.b_higher_pairs)+' B is higher; '+fmt(ties)+' tie. Cliff\'s delta = ('+fmt(l.a_higher_pairs)+' − '+fmt(l.b_higher_pairs)+') ÷ '+fmt(l.pairs)+' = <b>'+l.delta_permille+' permille</b>. In words: pick one from each group at random; the chance A is higher minus the chance B is higher is about '+(l.delta_permille/1000).toFixed(2)+'.</li>'
 +'<li><b>Could shuffling do this?</b> Reshuffle which items count as A, '+fmt(l.perms)+' times (a fixed seed). '+fmt(l.perm_count)+' shuffles gave an effect at least this large, so p = ('+l.perm_count+' + 1) ÷ ('+l.perms+' + 1) = <b>'+l.p+'</b>'+(l.perm_count===0?' <span class="small">(the smallest p that '+fmt(l.perms)+' shuffles can give: the true p is below it)</span>':'')+'.</li>'
 +'<li><b>Correct for asking '+D.looks.m+' questions.</b> Benjamini-Hochberg turns the '+D.looks.m+' p-values into q = <b>'+(l.q||'–')+'</b>'+(l.q?' ≈ '+(eval(l.q)).toFixed(4):'')+', the expected share of false alarms among the looks called.</li>'
 +'<li><b>Stress it.</b> '+ck+'.</li>'
 +'<li><b>Grade.</b> <span class="g-'+l.grade+'"><b>'+l.grade+'</b></span> ('+esc(l.reason)+'). The most you may say: <i>'+esc(l.say_at_most)+'</i>. This is a robustness check, not the probability that the claim is true.</li></ol></div>';}
"""
