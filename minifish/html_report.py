"""Build one self-contained HTML page for a run: inputs, every persona and answer, the feed, and the maths."""
from __future__ import annotations

import base64
import json
import math
import mimetypes
from pathlib import Path

DEFAULTS = {"min_active": 0.3, "max_active": 0.6, "persona_batch": 10, "poll_batch": 5, "round_batch": 10,
            "min_follow": 4, "max_follow": 8, "effort": "low"}


def _img(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def build(run: Path, brief_override: str | None = None) -> Path:
    res = json.loads((run / "results.json").read_text())
    pers = json.loads((run / "personas.json").read_text())
    posts = json.loads((run / "posts.json").read_text())
    events = json.loads((run / "events.json").read_text())
    caps = json.loads((run / "image_descriptions.json").read_text())
    meta = res["meta"]
    cfg = {**DEFAULTS, **meta.get("config", {})}
    brief = brief_override or meta.get("brief", "")

    images = {}
    for k, key in (("A", "set_a"), ("B", "set_b")):
        folder = Path(meta[key])
        images[k] = [{"file": f, "src": _img(folder / f) if (folder / f).exists() else "",
                      "desc": c["description"], "text": c["visible_text"]}
                     for f, c in zip(caps[k]["image_files"], caps[k]["images"])]

    n = meta["agents"]
    rounds = res["rounds"]
    stages = [
        {"name": "Read each image set", "calls": 2, "what": "Model describes every image factually and copies its text."},
        {"name": "Plan audience segments", "calls": 1 if pers.get("segments") else 0,
         "what": "Brief is split into 4-6 fixed segments with a share each."},
        {"name": "Generate personas", "calls": math.ceil(n / cfg["persona_batch"]),
         "what": f"{n} people, {cfg['persona_batch']} per call, each tied to a segment slot."},
        {"name": "First-impression poll", "calls": math.ceil(n / cfg["poll_batch"]),
         "what": f"Everyone sees both sets as real images, {cfg['poll_batch']} people per call."},
    ] + [{"name": f"Feed round {r['round']}", "calls": math.ceil(r["active"] / cfg["round_batch"]),
          "what": f"{r['active']} active people scroll, like, reply, post."} for r in rounds] + [
        {"name": "Final poll", "calls": math.ceil(n / cfg["poll_batch"]),
         "what": "Everyone sees the images again plus what their feed said."},
        {"name": "Write narrative", "calls": 1 if res.get("narrative") else 0,
         "what": "Model writes the story around numbers already computed in code."},
    ]

    data = {"meta": meta, "cfg": cfg, "brief": brief, "images": images, "segments": pers.get("segments", []),
            "personas": pers["personas"], "follows": pers["follows"], "posts": posts, "events": events,
            "first": res["first_poll"], "final": res["final_poll"], "v1": res["verdict_first"],
            "v2": res["verdict_final"], "switches": res["switches"], "rounds": rounds,
            "social": res["social"], "story": res.get("narrative"), "first_rows": res["first_rows"],
            "final_rows": res["final_rows"], "stages": stages}
    # the page is meant to be shared: keep only folder names, never full local paths
    data["meta"] = {**meta, "set_a": Path(meta["set_a"]).name, "set_b": Path(meta["set_b"]).name}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.replace("__DATA__", blob)
    out = run / "report.html"
    out.write_text(html)
    return out


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Swarm A/B run report</title>
<meta name="claude:search" content="A report page for a simulated audience test comparing two image sets. It shows the input images, every simulated persona with their scores and reasons, the social feed they discussed in, and the formulas behind the final verdict. Looks like a newspaper graphics page with bars, interval charts and persona cards. Also called a synthetic user panel or swarm simulation report.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;600;800&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;--bg:light-dark(#ffe3dc,#1c1512);--card:light-dark(#fff6f3,#271d19);--ink:light-dark(#1a1817,#f3e9e4);--mute:light-dark(#6b5f5a,#b8a8a1);--rule:light-dark(#e9c6bc,#3d2f2a);--a:light-dark(#0d7680,#3fb3bd);--b:light-dark(#990f3d,#e0507f);--n:light-dark(#a89892,#6e605a)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
html{scroll-padding-top:72px}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Libre Franklin",system-ui,sans-serif;overflow-x:clip}
.band{padding-block:clamp(28px,4vw,56px);padding-inline:max(5vw,16px)}
.wrap{max-width:1240px;margin:0 auto}
h1{font-weight:800;font-size:clamp(32px,5vw,50px);line-height:1.05;margin:0 0 12px}
h2{font-weight:800;font-size:clamp(24px,3vw,32px);line-height:1.1;margin:0 0 6px}
h3{font-size:18px;margin:18px 0 6px}
p{max-width:70ch;margin:6px 0}
.mute{color:var(--mute)}
.sm{font-size:14px}
nav.scroll{display:flex;gap:6px;padding:10px max(5vw,16px);border-bottom:1px solid var(--rule);background:var(--bg)}
nav a{flex:none;color:var(--ink);text-decoration:none;padding:8px 12px;border-radius:999px;font-size:14px;font-weight:600}
nav a:hover,nav a:focus-visible{background:var(--card)}
@media(min-width:900px){nav.scroll{position:sticky;top:0;z-index:5}}
.scroll{overflow-x:auto}
.hero{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:clamp(20px,3vw,40px);align-items:start}
@media(max-width:820px){.hero{grid-template-columns:minmax(0,1fr)}}
.figs{display:flex;flex-wrap:wrap;gap:22px;margin:16px 0}
.fig b{display:block;font-size:clamp(30px,4vw,44px);font-weight:800;line-height:1}
.fig span{font-size:14px;color:var(--mute)}
.sets{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}
.set h3{margin:0 0 8px;display:flex;align-items:center;gap:8px}
.chip{display:inline-block;padding:2px 9px;border-radius:999px;color:#fff;font-size:13px;font-weight:600}
.ca{background:var(--a)}.cb{background:var(--b)}.cn{background:var(--n)}
.thumbs{display:grid;gap:8px}
.thumbs img{width:100%;display:block;border-radius:6px;border:1px solid var(--rule)}
.prefbar{display:flex;height:34px;border-radius:6px;overflow:hidden;margin:6px 0 2px}
.prefbar div{display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:14px;white-space:nowrap}
.row{display:grid;grid-template-columns:9em minmax(0,1fr);gap:10px;align-items:center;margin:6px 0}
.steps{display:grid;gap:6px}
.step{display:grid;grid-template-columns:2.2em minmax(0,1fr) 5.5em;gap:10px;align-items:center;background:var(--card);padding:10px 12px;border-radius:8px}
.step i{font-style:normal;font-weight:800;color:var(--b)}
.step .bar{height:8px;background:var(--a);border-radius:4px;margin-top:4px}
.grid2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px}
@media(max-width:760px){.grid2,.sets{grid-template-columns:minmax(0,1fr)}}
.imgcard{background:var(--card);border-radius:8px;padding:10px;display:grid;grid-template-columns:120px minmax(0,1fr);gap:12px;margin-bottom:8px}
@media(max-width:480px){.imgcard{grid-template-columns:minmax(0,1fr)}}
.imgcard img{width:100%;border-radius:4px}
.quote{white-space:pre-line;font-size:14px;background:var(--bg);padding:6px 8px;border-radius:4px;margin-top:4px}
.ci{position:relative;height:30px;border-left:1px solid var(--rule);border-right:1px solid var(--rule);background:linear-gradient(var(--rule),var(--rule)) 50% 50%/100% 1px no-repeat}
.ci .z{position:absolute;top:0;bottom:0;width:2px;background:var(--mute)}
.ci .w{position:absolute;top:12px;height:6px;border-radius:3px;background:var(--b);opacity:.35}
.ci .d{position:absolute;top:8px;width:14px;height:14px;margin-left:-7px;border-radius:50%;background:var(--b)}
.axis{display:flex;justify-content:space-between;font-size:13px;color:var(--mute)}
.scores{display:grid;gap:10px}
.sc{display:grid;grid-template-columns:6em minmax(0,1fr);gap:10px;align-items:center}
.sc .t{display:grid;gap:3px}
.sc .t div{height:14px;border-radius:3px;position:relative}
.sc .t div span{position:absolute;left:calc(100% + 6px);top:-3px;font-size:13px;white-space:nowrap}
table{border-collapse:collapse;width:100%;font-size:15px}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--rule);vertical-align:top}
th{font-weight:600;font-size:14px;color:var(--mute)}
.formula{background:var(--card);border-radius:8px;padding:14px 16px;margin:10px 0}
.formula code{display:block;font:15px/1.5 ui-monospace,Menlo,monospace;overflow-x:auto;white-space:pre;padding:8px 0}
.ok{color:var(--a);font-weight:700}.no{color:var(--b);font-weight:700}
.controls{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
input,select{font:16px "Libre Franklin",sans-serif;min-height:44px;padding:6px 10px;border:1px solid var(--rule);border-radius:8px;background:var(--card);color:var(--ink)}
input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid var(--a);outline-offset:2px}
.people{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,330px),1fr));gap:12px}
.p{background:var(--card);border-radius:10px;padding:12px 14px;border-top:5px solid var(--n)}
.p.A{border-top-color:var(--a)}.p.B{border-top-color:var(--b)}
.p h4{margin:0;font-size:17px}
.p .tags{display:flex;flex-wrap:wrap;gap:5px;margin:6px 0}
.p .tags span{font-size:13px;background:var(--bg);padding:1px 7px;border-radius:999px}
.mini{display:grid;grid-template-columns:4.5em repeat(4,minmax(0,1fr));gap:2px 6px;font-size:13px;margin:8px 0}
.mini b{font-weight:600}
summary{cursor:pointer;font-weight:600;font-size:14px;min-height:32px;padding-top:6px}
.feed{display:grid;gap:10px}
.post{background:var(--card);border-radius:8px;padding:10px 14px;border-left:5px solid var(--n)}
.post.A{border-left-color:var(--a)}.post.B{border-left-color:var(--b)}
.post .rep{margin:6px 0 0 14px;font-size:14px}
.verdict{font-size:20px;font-weight:800}
@media(max-width:600px){table{font-size:13px}.stack thead{display:none}.stack tr{display:grid;padding-block:10px}.stack td{display:flow-root;border:0;padding:3px 0;padding-inline-start:8em;text-align:start}.stack td::before{content:attr(data-l);float:inline-start;width:7.5em;margin-inline-start:-8em;white-space:normal}.stack td:empty{display:none}}
</style>
<script>new MutationObserver(()=>{for(const c of document.querySelectorAll('.stack td:not([data-l])')){let i=0,p=c;while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}}).observe(document,{childList:true,subtree:true})</script>
</head><body>
<nav class="scroll" aria-label="Sections"><a href="#top">Result</a><a href="#inputs">Inputs</a><a href="#pipeline">How it ran</a><a href="#people">Personas</a><a href="#feed">Feed</a><a href="#maths">Formulas</a><a href="#caveats">Caveats</a></nav>

<section class="band" id="top"><div class="wrap hero">
 <div>
  <p class="mute sm" id="runline"></p>
  <h1 id="headline">Loading the run…</h1>
  <p id="sub"></p>
  <div class="figs" id="figs"></div>
  <h3>Which set did people prefer?</h3>
  <div id="prefs"></div>
  <p class="sm mute">Each simulated person counts as one vote. No persona is weighted more than another in the verdict.</p>
 </div>
 <div class="sets" id="heroSets"></div>
</div></section>

<section class="band" id="inputs"><div class="wrap">
 <h2>The inputs</h2>
 <p class="mute">Two folders of images and one short brief. During the run the sets were called by neutral codenames so the letters A and B could not sway anyone.</p>
 <h3>Brief given to the tool</h3>
 <div class="quote" id="brief"></div>
 <div class="grid2" style="margin-top:18px" id="imgDetail"></div>
</div></section>

<section class="band" id="pipeline"><div class="wrap">
 <h2>How the run worked, step by step</h2>
 <p class="mute" id="pipeSub"></p>
 <div class="steps" id="steps"></div>
 <h3>Audience segments the population was built from</h3>
 <div id="segs"></div>
 <h3>Gender mix</h3>
 <div id="gender"></div>
</div></section>

<section class="band" id="people"><div class="wrap">
 <h2>Every persona and what they said</h2>
 <p class="mute">Each card is one simulated person: who they are, their simulation settings, their scores for both sets before and after the feed, their favourite image and their reason in their own words. Card colour shows their final choice.</p>
 <div class="controls">
  <input id="q" type="search" placeholder="Search name, job, reason" aria-label="Search personas">
  <select id="fseg" aria-label="Filter by segment"></select>
  <select id="fpref" aria-label="Filter by final choice"><option value="">Any final choice</option><option value="A">Chose A</option><option value="B">Chose B</option><option value="none">No preference</option><option value="sw">Changed their mind</option></select>
 </div>
 <p class="sm mute" id="pcount"></p>
 <div class="people" id="plist"></div>
</div></section>

<section class="band" id="feed"><div class="wrap">
 <h2>The social feed</h2>
 <p class="mute" id="feedSub"></p>
 <div id="actions"></div>
 <h3>All posts, most engaged first</h3>
 <div class="feed" id="posts"></div>
</div></section>

<section class="band" id="maths"><div class="wrap">
 <h2>Formulas behind the verdict</h2>
 <p class="mute">Numbers are computed in plain Python from the answers. The language model only plays the people and writes the narrative; it never computes or adjusts a figure.</p>

 <h3>1. Preference share and its uncertainty (Wilson interval)</h3>
 <div class="formula" id="fWilson"></div>

 <h3>2. Score differences, paired per person</h3>
 <p class="mute sm">Every person rated both sets, so the fair comparison is each person's own difference, d = score(B) − score(A), averaged. The dot is the mean difference; the band is its 95% interval; the grey line is zero.</p>
 <div class="grid2"><div id="scoreBars"></div><div id="diffs"></div></div>
 <div class="formula" id="fPaired"></div>

 <h3>3. Verdict rule</h3>
 <div class="formula" id="fVerdict"></div>

 <h3>4. Fairness checks</h3>
 <div class="formula" id="fFair"></div>

 <h3>5. How the simulated world is wired</h3>
 <div class="formula" id="fWorld"></div>
</div></section>

<section class="band" id="caveats"><div class="wrap">
 <h2>What this can and cannot tell you</h2>
 <ul id="cav"></ul>
</div></section>

<script id="data" type="application/json">__DATA__</script>
<script>
{
const D = JSON.parse(document.getElementById('data').textContent);
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct = x => Math.round(x * 100) + '%';
const M = D.meta, F1 = D.first, F2 = D.final;
const P = Object.fromEntries(D.personas.map(p => [p.id, p]));
const R1 = Object.fromEntries(D.first_rows.map(r => [r.persona_id, r]));
const R2 = Object.fromEntries(D.final_rows.map(r => [r.persona_id, r]));
const KEYS = ['appeal','clarity','trust','intent'];
const lab = {A: 'Set A', B: 'Set B', none: 'No preference'};
const cls = {A: 'ca', B: 'cb', none: 'cn'};

// hero
$('runline').textContent = `${M.agents} simulated people · ${M.rounds} feed rounds · model ${M.model} via ${M.backend} CLI · ${M.llm.calls} model calls · ${Math.round(M.wall_seconds/60)} min`;
const win = F2.preferred.B >= F2.preferred.A ? 'B' : 'A';
$('headline').textContent = `${D.v2.charAt(0).toUpperCase() + D.v2.slice(1)}: ${F2.preferred[win]} of ${F2.respondents} chose ${win}`;
$('sub').innerHTML = `${D.story?.headline ? esc(D.story.headline) + ' ' : ''}<span class="mute">Verdict computed by the rule in the formulas section. Before any discussion it was: ${esc(D.v1)}.</span>`;
const fig = (v, t) => `<div class="fig"><b>${esc(v)}</b><span>${esc(t)}</span></div>`;
$('figs').innerHTML = [
  fig(`${F2.preferred.B} / ${F2.respondents}`, 'chose B in the final poll'),
  fig(pct(F2.B_win_rate_among_decided), `B win rate, 95% CI ${pct(F2.B_win_rate_95ci[0])}–${pct(F2.B_win_rate_95ci[1])}`),
  fig((F2.paired_diff_B_minus_A.intent.mean > 0 ? '+' : '') + F2.paired_diff_B_minus_A.intent.mean, 'intent to act, B minus A (1–10 scale)')
].join('');
const prefBar = (s, title) => {
  const t = s.respondents || 1, p = s.preferred;
  const seg = k => p[k] ? `<div class="${cls[k]}" style="width:${p[k]/t*100}%" title="${lab[k]}: ${p[k]}">${p[k] >= t*0.06 ? (k==='none'?'–':k)+' '+p[k] : ''}</div>` : '';
  return `<div class="row"><span class="sm">${title}</span><div class="prefbar">${seg('A')}${seg('none')}${seg('B')}</div></div>`;
};
$('prefs').innerHTML = prefBar(F1, 'First impressions') + prefBar(F2, 'After the feed');
$('heroSets').innerHTML = ['A','B'].map(k => `<div class="set"><h3><span class="chip ${cls[k]}">Set ${k}</span><span class="sm mute">${D.images[k].length} images</span></h3>
  <div class="thumbs">${D.images[k].map(i => i.src ? `<img src="${i.src}" alt="${esc(i.desc)}">` : '').join('')}</div></div>`).join('');

// inputs
$('brief').textContent = D.brief || '(brief not stored for this run)';
$('imgDetail').innerHTML = ['A','B'].map(k => `<div><h3><span class="chip ${cls[k]}">Set ${k}</span> called “${esc(M.codenames[k])}” during the run</h3>
  ${D.images[k].map((i, n) => `<div class="imgcard">${i.src ? `<img src="${i.src}" alt="">` : '<div></div>'}<div><b>Image ${n+1}</b> <span class="mute sm">${esc(i.file)}</span><p class="sm">${esc(i.desc)}</p><div class="quote">${esc(i.text)}</div></div></div>`).join('')}</div>`).join('');

// pipeline
const maxc = Math.max(...D.stages.map(s => s.calls), 1);
$('pipeSub').textContent = `${D.stages.reduce((a,s)=>a+s.calls,0)} model calls planned across ${D.stages.length} steps (actual: ${M.llm.calls}, including retries). Calls run ${M.config?.workers ?? 3} at a time.`;
$('steps').innerHTML = D.stages.map((s, i) => `<div class="step"><i>${i+1}</i><div><b>${esc(s.name)}</b> <span class="sm mute">${esc(s.what)}</span><div class="bar" style="width:${s.calls/maxc*100}%"></div></div><span class="sm">${s.calls} call${s.calls===1?'':'s'}</span></div>`).join('');
const segCount = {};
D.personas.forEach(p => segCount[p.segment] = (segCount[p.segment] || 0) + 1);
$('segs').innerHTML = `<div class="scroll"><table class="stack"><thead><tr><th>Segment</th><th>Planned share</th><th>People</th><th>Final: A / B / none</th><th>Description</th></tr></thead><tbody>${
  (D.segments.length ? D.segments : Object.keys(segCount).map(n => ({name: n, share: null, description: ''}))).map(s => {
   const c = F2.by_segment[s.name] || {};
   return `<tr><td><b>${esc(s.name)}</b></td><td>${s.share != null ? pct(s.share) : '–'}</td><td>${segCount[s.name] || 0}</td><td>${c.A||0} / ${c.B||0} / ${c.none||0}</td><td class="sm">${esc(s.description)}</td></tr>`;}).join('')}</tbody></table></div>`;

const gc = {};
D.personas.forEach(p => gc[p.gender] = (gc[p.gender] || 0) + 1);
$('gender').innerHTML = `<p class="sm mute">Requested: ${esc(D.cfg.gender_mix || 'not set (model chose)')}. Counts are dealt out exactly, then shuffled across segments.</p>` +
  Object.entries(gc).map(([g, n]) => { const c = (F2.by_gender || {})[g] || {};
   return `<div class="row"><span class="sm"><b>${esc(g)}</b> ${n} (${pct(n / D.personas.length)})</span><div style="display:flex;align-items:center;gap:8px"><div style="height:14px;width:${n / D.personas.length * 100}%;background:var(--a);border-radius:3px"></div><span class="sm">final: A ${c.A || 0} · B ${c.B || 0} · none ${c.none || 0}</span></div></div>`; }).join('');

// personas
const follows = D.follows, followers = {};
Object.entries(follows).forEach(([a, list]) => list.forEach(b => (followers[b] = followers[b] || []).push(+a)));
const acts = {};
D.events.forEach(e => (acts[e.agent] = acts[e.agent] || []).push(e));
$('fseg').innerHTML = '<option value="">All segments</option>' + Object.keys(segCount).map(s => `<option>${esc(s)}</option>`).join('');
const scoreRow = (label, r) => r ? `<b>${label}</b>${KEYS.map(k => `<span>${r.scores.A[k]} vs ${r.scores.B[k]}</span>`).join('')}` : '';
const card = p => {
  const a = R1[p.id], b = R2[p.id], fin = b?.preferred ?? 'none';
  const changed = a && b && a.preferred !== b.preferred;
  const myActs = (acts[p.id] || []).filter(e => e.type !== 'do_nothing');
  return `<article class="p ${fin}">
   <h4>${esc(p.name)}, ${esc(p.age)}</h4>
   <div class="sm mute">${esc(p.occupation)} · ${esc(p.location)}</div>
   <div class="tags"><span>${esc(p.segment)}</span><span>${esc(p.gender)}</span><span>${esc(p.stance)}</span><span>MBTI ${esc(p.mbti)}</span><span>${p.follower_count} followers</span></div>
   <div class="sm"><span class="chip ${cls[a?.preferred ?? 'none']}">first: ${esc(a?.preferred ?? '–')}</span> → <span class="chip ${cls[fin]}">final: ${esc(fin)}</span>${changed ? ' <b>changed mind</b>' : ''}</div>
   <div class="mini"><span></span>${KEYS.map(k => `<b>${k}</b>`).join('')}${scoreRow('First', a)}${scoreRow('Final', b)}</div>
   <div class="sm mute">Scores shown as A vs B, 1–10.${b ? ` Favourite image: A${b.favourite.A}, B${b.favourite.B}.` : ''}</div>
   <div class="quote">“${esc(b?.reason ?? a?.reason ?? '')}”</div>
   <details><summary>Profile, settings and feed activity</summary>
    <p class="sm">${esc(p.persona)}</p>
    <p class="sm mute">Bio: ${esc(p.bio)}</p>
    <p class="sm">activity_level <b>${p.activity_level}</b> · sentiment_bias <b>${p.sentiment_bias}</b> · influence_weight <b>${p.influence_weight}</b></p>
    <p class="sm">Follows: ${(follows[p.id] || []).map(i => esc(P[i]?.name)).join(', ') || 'nobody'}</p>
    <p class="sm">Followed by: ${(followers[p.id] || []).map(i => esc(P[i]?.name)).join(', ') || 'nobody'}</p>
    ${a ? `<p class="sm">First reaction: “${esc(a.reason)}”</p>` : ''}
    ${a?.would_post ? `<p class="sm">First post: “${esc(a.post_text)}”</p>` : ''}
    <p class="sm">Feed actions: ${myActs.length ? myActs.map(e => `round ${e.round} ${e.type}${e.post_id != null ? ' #' + e.post_id : ''}${e.text ? ': “' + esc(e.text) + '”' : ''}`).join('; ') : 'scrolled past every time'}</p>
   </details></article>`;
};
const drawPeople = () => {
  const q = $('q').value.toLowerCase(), s = $('fseg').value, f = $('fpref').value;
  const list = D.personas.filter(p => {
    const a = R1[p.id], b = R2[p.id];
    if (s && p.segment !== s) return false;
    if (f === 'sw' && !(a && b && a.preferred !== b.preferred)) return false;
    if (f && f !== 'sw' && (b?.preferred ?? 'none') !== f) return false;
    if (q && !(p.name + ' ' + p.occupation + ' ' + (b?.reason || '') + ' ' + (a?.reason || '')).toLowerCase().includes(q)) return false;
    return true;
  });
  $('pcount').textContent = `Showing ${list.length} of ${D.personas.length} personas.`;
  $('plist').innerHTML = list.map(card).join('');
};
['q','fseg','fpref'].forEach(id => $(id).addEventListener('input', drawPeople));
drawPeople();
addEventListener('claude:export', e => e.detail.setRows('#plist', D.personas.map(p => ({
  Name: p.name, Age: p.age, Segment: p.segment, Stance: p.stance, First: R1[p.id]?.preferred, Final: R2[p.id]?.preferred,
  'Intent A': R2[p.id]?.scores.A.intent, 'Intent B': R2[p.id]?.scores.B.intent, Reason: R2[p.id]?.reason}))));

// feed
const ac = D.social.actions;
$('feedSub').textContent = `${D.rounds.length} rounds. Active people per round: ${D.rounds.map(r => r.active).join(', ')}. Posts written: ${D.posts.length} (first-poll posts plus new ones). Coloured edge = author's final choice.`;
const totA = Object.values(ac).reduce((a, b) => a + b, 0) || 1;
$('actions').innerHTML = ['like','comment','repost','create_post','do_nothing'].map(k => `<div class="row"><span class="sm">${k.replace('_',' ')}</span><div style="display:flex;align-items:center;gap:8px"><div style="height:14px;width:${(ac[k]||0)/totA*100}%;background:var(--a);border-radius:3px"></div><span class="sm">${ac[k]||0}</span></div></div>`).join('');
const score = p => p.likes.length + 2 * p.reposts.length + 1.5 * p.comments.length;
$('posts').innerHTML = [...D.posts].sort((a, b) => score(b) - score(a)).map(p => {
  const side = R2[p.author]?.preferred ?? 'none';
  return `<div class="post ${side}"><b>#${p.id} ${esc(p.author_name)}</b> <span class="sm mute">${esc(P[p.author]?.segment)} · round ${p.round} · ${p.likes.length} likes · ${p.reposts.length} reposts · ${p.comments.length} replies · rank score ${score(p)}</span>
   <div>${esc(p.text)}</div>${p.comments.map(c => `<div class="rep"><b>${esc(P[c.author]?.name)}</b> (round ${c.round}): ${esc(c.text)}</div>`).join('')}</div>`;
}).join('');

// maths
const nA = F2.preferred.A, nB = F2.preferred.B, nd = nA + nB, ph = nd ? nB / nd : 0;
$('fWilson').innerHTML = `<p class="sm">Only people who picked a side count (n = A + B). Wilson's interval stays honest at small n and near 0% or 100%, where the plain ± formula breaks.</p>
<code>p̂ = B / (A + B) = ${nB} / ${nd} = ${ph.toFixed(3)}
centre = (p̂ + z²/2n) / (1 + z²/n)          z = 1.96 for 95%
half   = z·√(p̂(1−p̂)/n + z²/4n²) / (1 + z²/n)
95% CI = ${F2.B_win_rate_95ci[0]} to ${F2.B_win_rate_95ci[1]}</code>
<p class="sm">First impressions: ${F1.preferred.B} of ${F1.preferred.A + F1.preferred.B} → CI ${F1.B_win_rate_95ci[0]} to ${F1.B_win_rate_95ci[1]}.</p>`;
$('scoreBars').innerHTML = `<div class="scores">${KEYS.map(k => `<div class="sc"><b class="sm">${k}</b><div class="t">
  <div class="ca" style="width:${F2.scores[k].A.mean*9}%"><span>A ${F2.scores[k].A.mean}</span></div>
  <div class="cb" style="width:${F2.scores[k].B.mean*9}%"><span>B ${F2.scores[k].B.mean}</span></div></div></div>`).join('')}</div><p class="sm mute">Mean final-poll score out of 10.</p>`;
const lim = 5, x = v => (v + lim) / (2 * lim) * 100;
$('diffs').innerHTML = KEYS.map(k => { const d = F2.paired_diff_B_minus_A[k];
  return `<div class="row"><span class="sm"><b>${k}</b> ${d.mean > 0 ? '+' : ''}${d.mean}</span><div class="ci"><div class="z" style="left:50%"></div><div class="w" style="left:${x(d.lo)}%;width:${x(d.hi)-x(d.lo)}%"></div><div class="d" style="left:${x(d.mean)}%"></div></div></div>`; }).join('') +
  `<div class="row"><span></span><div class="axis"><span>−5 A better</span><span>0</span><span>B better +5</span></div></div>`;
const di = F2.paired_diff_B_minus_A.intent;
$('fPaired').innerHTML = `<code>dᵢ = scoreᵢ(B) − scoreᵢ(A)            for each person i
mean d = Σ dᵢ / n
95% CI = mean d ± 1.96 · sd(d) / √n
intent: mean ${di.mean}, CI ${di.lo} to ${di.hi}, n = ${di.n}</code>`;
const ex = d => d.lo != null && (d.lo > 0 || d.hi < 0);
const c1 = F2.B_win_rate_95ci[0] > 0.5, c1a = F2.B_win_rate_95ci[1] < 0.5;
const c2 = ex(F2.paired_diff_B_minus_A.intent), c3 = ex(F2.paired_diff_B_minus_A.appeal);
const mk = b => b ? '<span class="ok">yes</span>' : '<span class="no">no</span>';
$('fVerdict').innerHTML = `<code>if   lower CI of B win rate > 0.5  AND (intent CI excludes 0 OR appeal CI excludes 0) → "B clearly preferred"
elif upper CI of B win rate < 0.5  AND (intent CI excludes 0 OR appeal CI excludes 0) → "A clearly preferred"
elif B win rate > 0.55 → "leans B (not conclusive)"
elif B win rate < 0.45 → "leans A (not conclusive)"
else → "no clear difference"</code>
<p class="sm">This run: lower CI ${F2.B_win_rate_95ci[0]} &gt; 0.5? ${mk(c1)} · upper CI &lt; 0.5? ${mk(c1a)} · intent CI excludes 0? ${mk(c2)} · appeal CI excludes 0? ${mk(c3)}</p>
<p class="verdict">→ ${esc(D.v2)}</p>
<p class="sm mute">Clarity and trust are reported but do not decide the verdict. No persona, segment or influence weight is applied: one person, one vote.</p>`;
const fs = F2.shown_first_won, fp = F2.favourite_shown_position || {};
const fpt = (fp.first||0) + (fp.last||0) + (fp.middle||0);
$('fFair').innerHTML = `<p class="sm"><b>Set order.</b> Polls run in batches of ${D.cfg.poll_batch}; even batches see A first, odd batches see B first. If order mattered, the set shown first would win far more than half the time. Here it won <b>${fs.count} of ${fs.of_decided} (${pct(fs.rate || 0)})</b> in the final poll and ${pct(F1.shown_first_won.rate || 0)} in the first.</p>
<p class="sm"><b>Image order inside a set.</b> Shuffled per batch with a fixed seed, then mapped back to the real file. Favourite was the image shown first ${fp.first||0}×, last ${fp.last||0}×, in between ${fp.middle||0}×${fpt ? ` (chance would be about ${Math.round(fpt/3)} each for 3-image sets)` : ''}. A tilt to “last” is a model habit; shuffling spreads it evenly instead of handing it to one image.</p>
<p class="sm"><b>Codenames.</b> Set A was “${esc(M.codenames.A)}” and Set B “${esc(M.codenames.B)}” in every prompt.</p>
<p class="sm"><b>Same people for both sets.</b> Every persona judged both sets, so differences between people cancel out in the paired scores.</p>`;
$('fWorld').innerHTML = `<code>Followers:   each person follows k ∈ [${D.cfg.min_follow}, ${D.cfg.max_follow}] others
             P(follow q) ∝ influence_weight(q) × (2 if same segment else 1)
             follower_count = 50 × influence_weight² + random(0..40)   (shown to others in the feed)
Activation:  per round, target = random(${D.cfg.min_active}, ${D.cfg.max_active}) × ${M.agents}
             candidate if random() < activity_level(person); pick target people from candidates
Feed:        1 post from someone on the other side + newest posts from people you follow
             + trending posts, max 8.  rank score = likes + 2 × reposts + 1.5 × replies
Prompts:     persona card + their first reaction + their feed; 1–2 actions each
             (post, reply, like, repost, or nothing) and their current preference</code>
<p class="sm mute">These settings shape who sees what during the feed rounds. They never enter the verdict maths above.</p>`;

$('cav').innerHTML = [
  'One language model plays all the people. Treat the result as a quick directional check before a real test, never as a substitute for one.',
  'One run is one sample. Re-run with the same personas file and a different seed to see whether the verdict holds.',
  `Feed rounds rarely change minds here (${D.rounds.map(r => r.switched).reduce((a,b)=>a+b,0)} switches during rounds). The two polls carry the result.`,
  'During the feed rounds people read the factual image descriptions; both polls show the real images.',
  'Images and the brief are sent to the model provider. Keep personal data out of them.'
].map(t => `<li>${esc(t)}</li>`).join('');
}
</script>
</body></html>
"""
