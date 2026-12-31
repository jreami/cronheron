"""The self-contained dashboard page. ``__NONCE__`` is filled in per request."""

from __future__ import annotations

from .logo import ICON, MARK

STYLE = r"""
:root{color-scheme:dark;--bg:#0b1026;--panel:#141b38;--sunk:#0e1430;--line:#2a3564;
--text:#e9edff;--muted:#98a3cf;--cyan:#5ee6d0;--violet:#8b7cff;--amber:#ffb454;--coral:#ff6b7a;
--lift:0 1px 0 #ffffff14 inset,0 18px 40px -18px #000a,0 4px 12px -6px #0008;
--mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace}
:root[data-theme=light]{color-scheme:light;--bg:#eceffa;--panel:#fff;--sunk:#f4f6fd;
--line:#cfd6ee;--text:#141a35;--muted:#55608a;--cyan:#087f70;--violet:#5a46d6;--amber:#955a00;
--coral:#c22d45;--lift:0 18px 40px -22px #2a356455,0 3px 8px -5px #2a356444}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;height:100vh;height:100dvh;overflow:hidden;color:var(--text);
font:14px/1.55 system-ui,sans-serif;
background:radial-gradient(900px 500px at 85% -5%,#8b7cff2e,transparent 65%),
radial-gradient(800px 500px at -10% 25%,#5ee6d01c,transparent 65%),var(--bg) fixed}
main{max-width:1180px;height:100%;margin:0 auto;padding:12px 16px 16px;display:flex;
flex-direction:column;gap:12px}
header{display:flex;justify-content:space-between;align-items:center;gap:12px}
h1{display:flex;align-items:center;margin:0;font:700 22px var(--mono);letter-spacing:-.02em}
h1 img{margin-right:9px;flex:none}h1 span{color:var(--cyan)}
h2{font-size:16px;margin:0 0 10px}
button,input,select,textarea{font:inherit;color:var(--text);background:var(--sunk);
border:1px solid var(--line);border-radius:8px;padding:8px 12px}
button{cursor:pointer;transition:transform .15s,border-color .15s,background .15s}
button:hover{border-color:var(--cyan);transform:translateY(-1px)}
button:active{transform:translateY(1px)}
button:disabled{opacity:.4;cursor:default;transform:none}
:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
.panel{background:linear-gradient(180deg,#ffffff0a,transparent 120px),var(--panel);
border:1px solid var(--line);border-radius:16px;padding:18px;box-shadow:var(--lift);min-width:0}
.bar{padding:12px 14px}
.inputs{display:flex;gap:8px;flex-wrap:wrap;align-items:stretch}
#expr{flex:3 1 300px;min-width:0;font:600 clamp(20px,3vw,30px) var(--mono);padding:6px 14px;
border-radius:12px;box-shadow:0 2px 12px #0006 inset}
#expr:focus{border-color:var(--cyan);box-shadow:0 0 0 4px #5ee6d026,0 2px 12px #0006 inset}
#expr.bad{border-color:var(--coral);animation:shake .3s}
@keyframes shake{25%{translate:-5px}75%{translate:5px}}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:10px}
#tz{flex:1 1 170px;min-width:0}
.fields{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin-top:12px}
.field{display:flex;flex-direction:column;align-items:flex-start;text-align:left;gap:2px;
min-width:0;box-shadow:0 6px 14px -10px #000;overflow:hidden}
.field b{font:700 18px var(--mono);color:var(--cyan);max-width:100%;overflow:hidden;
text-overflow:ellipsis}
.field small{align-self:stretch;color:var(--muted);font-size:11px;line-height:1.3;
overflow-wrap:anywhere}
.field.on{border-color:var(--violet);background:#8b7cff22}
.chip{padding:2px 11px;font:12px var(--mono);border-radius:20px}
#desc{font-size:clamp(16px,2vw,20px);font-weight:600;margin:8px 2px 0;min-height:31px}
#desc.error{color:var(--coral);font-size:15px}
.fresh{animation:rise .35s ease-out}
@keyframes rise{from{opacity:0;translate:0 6px}}
.muted{color:var(--muted)}
.count{font:700 26px var(--mono);color:var(--violet);font-variant-numeric:tabular-nums}
.clocks{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;
margin-top:10px}
.clock{background:var(--sunk);border-radius:10px;padding:8px 10px}
.clock small{display:block;color:var(--muted)}
.tools{display:flex;gap:8px}
#theme,.round{display:grid;place-items:center;width:38px;height:38px;padding:0;border-radius:50%}
.round{font:700 17px var(--mono)}
dialog{width:min(760px,calc(100vw - 24px));height:min(580px,calc(100dvh - 16px));padding:0;
color:var(--text);background:var(--panel);border:1px solid var(--line);border-radius:14px}
dialog[open]{display:flex;flex-direction:column}
dialog::backdrop{background:rgb(5 8 20 / .6)}
.help-head{display:flex;justify-content:space-between;align-items:center;padding:8px 18px;
border-bottom:1px solid var(--line)}.help-head h2{margin:0}
#help-seg{margin:4px 18px 0;flex-wrap:wrap}
.help-body{display:flex;flex-direction:column;flex:1;min-height:0;
overflow:auto;padding:4px 18px 8px}
.help-body p{margin:6px 0}.help-body th,.help-body td{padding:4px 10px 4px 0}
.help-head .seg{border:0}.help-body h3{font-size:14px;margin:18px 0 8px}
.help-body th{text-align:left;font-weight:600;padding-right:16px;white-space:nowrap}
.help-body td{white-space:normal}.help-body table{width:100%}
.help-body .codes{min-width:520px}.help-body pre{overflow:auto;background:var(--sunk);
padding:10px;border-radius:8px;font:12px var(--mono)}
.help-body tr.hit{outline:2px solid var(--cyan)}
button.badge{background:none;cursor:help}
#theme svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;
stroke-linecap:round;stroke-linejoin:round;animation:turn .35s ease-out}
@keyframes turn{from{opacity:0;rotate:-90deg}}
#then li{display:flex;justify-content:space-between;gap:10px;padding:5px 2px;
border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}
.dialbox{display:flex;flex-direction:column;align-items:center;justify-content:center;
perspective:900px;min-height:0}
#dial{width:100%;max-width:360px;flex:1;min-height:0;transition:transform .2s ease-out;
filter:drop-shadow(0 18px 24px #0008)}
:root[data-theme=light] #dial{filter:drop-shadow(0 14px 20px #2a356433)}
#dial .face{fill:var(--sunk);stroke:var(--line);stroke-width:2}
#dial .ring{fill:none;stroke:var(--line);stroke-dasharray:2 5}
#dial text{fill:var(--muted);font:11px var(--mono)}
#dial .big{fill:var(--text);font:700 26px var(--mono)}
#dial .fire{stroke:var(--cyan);stroke-width:2.5;stroke-linecap:round;animation:appear .5s both}
@keyframes appear{from{opacity:0}}
#dial .hand{stroke:var(--violet);stroke-width:2}
#dial .hub{fill:var(--violet)}
#dial .trail{fill:url(#sweep)}
.pane li{padding:3px 0}
.badge{display:inline-block;border:1px solid;border-radius:20px;padding:0 9px;margin-right:6px;
font-size:12px;white-space:nowrap}
.red{color:var(--coral)}.amber{color:var(--amber)}.ok{color:var(--cyan)}
.link{background:none;border:0;padding:0;color:var(--cyan);text-decoration:underline}
nav{display:flex;gap:2px;position:relative}
nav button{background:none;border:0;border-radius:8px 8px 0 0;color:var(--muted);
padding:8px 16px}
nav button[aria-selected=true]{color:var(--text);font-weight:600}
.pip{display:inline-block;min-width:18px;margin-left:6px;border-radius:9px;font-size:11px;
line-height:18px;background:var(--amber);color:var(--bg)}
#ink{position:absolute;bottom:-4px;left:0;height:3px;border-radius:3px;
background:linear-gradient(90deg,var(--cyan),var(--violet));transition:translate .25s,width .25s}
.stage{flex:1;min-height:0;position:relative}
.view{position:absolute;inset:0;animation:rise .3s ease-out}
.scrolls{overflow:auto}
.column{display:flex;flex-direction:column;min-height:0}
.grow{flex:1;min-height:0;overflow:auto}
.top{margin-top:0}
.overview{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:12px;
height:100%;grid-template-rows:minmax(0,1fr)}
.inspector{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:12px;
height:100%;grid-template-rows:minmax(0,1fr)}
thead th{position:sticky;top:0;background:var(--panel)}
.tiles{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;
margin-bottom:16px}
.tiles .clock b{display:block;font:700 24px var(--mono);color:var(--violet)}
#view-insights h2{margin-top:16px}
#load{display:block;width:100%;min-width:320px}#load text{fill:var(--muted);font-size:11px}
#load rect{fill:var(--cyan);stroke:var(--line);stroke-width:.5}
#minutes{display:block;width:100%}#minutes rect{fill:var(--violet)}
.hours.flat{margin-left:0}
.meter{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr) 44px;gap:10px;
align-items:center;margin:4px 0}
.meter span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.meter svg{width:100%;height:10px}.meter rect{fill:var(--cyan)}
.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--muted);font-weight:500}
tbody tr:hover td{background:#8b7cff14}
tr.skipped td{background:#ff6b7a1f}tr.duplicate td,tr.ambiguous td{background:#ffb4541c}
#timeline{display:block;width:100%;height:96px;flex:none;margin:8px 0}
#timeline .axis{stroke:var(--line)}#timeline .grid{stroke:var(--line);stroke-dasharray:2 4}
#timeline text{fill:var(--muted);font-size:11px}
#timeline circle{fill:var(--cyan);animation:appear .4s both}
#timeline circle.skipped{fill:var(--coral)}#timeline circle.warn{fill:var(--amber)}
#year{display:block;min-width:640px;width:100%}
#year text{fill:var(--muted);font-size:10px}
#year rect{fill:var(--sunk);stroke:var(--line);stroke-width:.5;cursor:pointer}
#year rect.l1{fill:#5ee6d040}#year rect.l2{fill:#5ee6d080}
#year rect.l3{fill:#5ee6d0bf}#year rect.l4{fill:var(--cyan)}
#year rect.skipped{stroke:var(--coral);stroke-width:2.5}
#year rect.duplicate{stroke:var(--amber);stroke-width:2.5}
#year rect:hover{stroke:var(--text);stroke-width:1.5}
textarea{width:100%;min-height:60px;font:13px var(--mono);resize:none}
.lane{display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);gap:10px;width:100%;
text-align:left;align-items:center;margin:4px 0}
.lane span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.lane.on{border-color:var(--violet);background:#8b7cff22}
.lane svg{width:100%;height:22px}
.lane rect{fill:var(--cyan)}.lane rect.clash{fill:var(--amber)}
.hours{display:flex;justify-content:space-between;color:var(--muted);font-size:11px;
margin-left:242px}
/* Desktop windows: every view fits; long lists are split into pages. */
.paged{flex:1;min-height:0;overflow:hidden}
.pager{display:flex;justify-content:center;align-items:center;gap:10px;height:28px;flex:none;
font-size:12px}
.pager .chip{font-family:inherit}
.seg{display:flex;gap:4px;margin:10px 0 4px;flex:none;border-bottom:1px solid var(--line)}
.seg button{background:none;border:0;border-bottom:2px solid transparent;border-radius:0;
color:var(--muted);padding:4px 10px}
.seg button[aria-pressed=true]{color:var(--text);font-weight:600;border-bottom-color:var(--cyan)}
.pane{display:flex;flex-direction:column;flex:1;min-height:0}
.pane ul,.pane ol{margin:0;padding:0;list-style:none}
.pane li h2{margin:4px 0}
.split{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:18px;flex:1;
min-height:0}
.split>div{display:flex;flex-direction:column;min-height:0;min-width:0}
#stats{display:flex;flex-direction:column;height:100%;min-height:0}
#minutes{flex:1;min-height:40px}
@media (min-width:781px) and (min-height:561px) and (max-height:760px){
main{padding:8px 14px 10px;gap:8px}
.panel{padding:12px 14px;border-radius:12px}.bar{padding:8px 10px}
#expr{font-size:21px;padding:3px 12px}
.inputs button,#tz{padding:5px 10px}
#desc{font-size:15px;margin-top:4px;min-height:23px}
.fields{margin-top:0;gap:6px}.field{padding:6px 8px}.field b{font-size:15px}
.row{margin-top:6px}.clocks{margin-top:4px}.clock{padding:4px 8px}
.count{font-size:21px}h2{font-size:14px;margin-bottom:6px}
.seg{margin:6px 0 2px}th,td{padding:4px 8px}
#timeline{height:66px;margin:2px 0}
.tiles{margin-bottom:6px}.tiles .clock b{font-size:18px}
#view-insights h2{margin-top:6px}
.lane{margin:3px 0;padding:4px 10px}}
@media (min-width:781px) and (max-width:980px){
.overview{grid-template-columns:minmax(0,2.6fr) minmax(0,1fr)}
.field small{font-size:10px}}
@media (min-width:781px) and (min-height:561px) and (max-height:660px){
#view-overview .row:has(#presets){display:none}}
/* Small or short screens: let the page scroll normally. */
@media (max-width:780px),(max-height:560px){
body{height:auto;min-height:100vh;overflow:auto}
main{height:auto}
header{flex-wrap:wrap}
nav{order:3;width:100%;justify-content:space-between}
nav button{padding:8px 6px}
.stage{flex:none}
.view{position:static}
.overview,.inspector{grid-template-columns:minmax(0,1fr);grid-template-rows:none;height:auto}
.fields{grid-template-columns:repeat(3,minmax(0,1fr))}
.lane{grid-template-columns:minmax(0,1fr)}.hours{margin-left:0}
#dial{flex:none}
.pane,.paged,#stats{flex:none;height:auto}
.split,.tiles{grid-template-columns:minmax(0,1fr)}.clocks{grid-template-columns:1fr 1fr}
#minutes{height:90px;flex:none}
#load{min-width:560px}
textarea{min-height:160px}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;
transition:none!important}}
"""

BODY = r"""
<main>
<header>
  <h1><img src="__MARK__" alt="" width="34" height="34">cron<span>heron</span></h1>
  <nav role="tablist" aria-label="Sections">
    <button type="button" role="tab" id="tab-overview" data-view="overview"
      aria-controls="view-overview">Overview<span class="pip" id="pip" hidden></span></button>
    <button type="button" role="tab" id="tab-runs" data-view="runs"
      aria-controls="view-runs">Runs</button>
    <button type="button" role="tab" id="tab-calendar" data-view="calendar"
      aria-controls="view-calendar">Year</button>
    <button type="button" role="tab" id="tab-jobs" data-view="jobs"
      aria-controls="view-jobs">Inspector</button>
    <button type="button" role="tab" id="tab-insights" data-view="insights"
      aria-controls="view-insights">Insights</button>
    <div id="ink"></div>
  </nav>
  <div class="tools">
    <button id="help-open" type="button" class="round" title="Help" aria-label="Help"
      aria-haspopup="dialog">?</button>
    <button id="theme" type="button"></button>
  </div>
</header>

<section class="panel bar">
  <div class="inputs">
    <input id="expr" value="*/15 9-17 * * 1-5" aria-label="Cron expression" spellcheck="false"
      autocomplete="off" autocapitalize="off">
    <input id="tz" list="zones" aria-label="Timezone">
    <datalist id="zones"></datalist>
    <button id="my-tz" type="button">My timezone</button>
    <button id="copy-cron" type="button">Copy Cron</button>
    <button id="copy-json" type="button">Copy as JSON</button>
    <button id="share" type="button">Copy link</button>
  </div>
  <div id="desc" role="status"></div>
</section>

<div class="stage">
<section class="view" id="view-overview" role="tabpanel" aria-labelledby="tab-overview">
  <div class="overview">
    <div class="panel column">
      <div class="fields" id="fields"></div>
      <div class="row" id="options" hidden></div>
      <div class="row"><div class="row top" id="presets"><span class="muted">Try</span></div>
        <div class="row top" id="recent"></div></div>
      <div id="next-box">
        <span class="muted">Next run in </span><span class="count" id="countdown"></span>
        <div class="clocks" id="clocks"></div>
      </div>
      <div class="seg" id="over-seg">
        <button type="button" data-pane="pane-then">Following runs</button>
        <button type="button" data-pane="pane-findings">Warnings</button>
      </div>
      <div class="pane" id="pane-then"><div class="paged">
        <ol id="then" aria-label="Following runs"></ol></div></div>
      <div class="pane" id="pane-findings" hidden><div class="paged">
        <ul id="findings"></ul></div></div>
    </div>
    <div class="panel dialbox">
      <svg id="dial" viewBox="-130 -130 260 260" role="img"
        aria-label="24 hour dial of firing times"></svg>
      <div class="muted" id="dial-note"></div>
    </div>
  </div>
</section>

<section class="view panel column" id="view-runs" role="tabpanel" aria-labelledby="tab-runs">
  <div class="row top">
    <button id="from" type="button" class="chip" hidden></button>
    <button id="ics" type="button">Download calendar (.ics)</button>
    <button id="csv" type="button">Download CSV</button>
  </div>
  <svg id="timeline" role="img" aria-label="Timeline of upcoming runs"></svg>
  <div class="scroll paged" id="runs-box"><table>
    <thead><tr><th>#</th><th>Local time</th><th>UTC</th><th>In</th><th>Flags</th></tr></thead>
    <tbody id="runs"></tbody>
  </table></div>
</section>

<section class="view panel scrolls" id="view-calendar" role="tabpanel"
  aria-labelledby="tab-calendar">
  <h2>Runs per day</h2>
  <div class="scroll"><svg id="year" viewBox="0 0 770 118" role="group"
    aria-label="Runs per day for a year"></svg></div>
  <p class="muted">Brighter means more runs. A red or amber outline marks a clock change that
    skips or repeats a run. Select a day to list runs from there.</p>
</section>

<section class="view" id="view-jobs" role="tabpanel" aria-labelledby="tab-jobs">
  <div class="inspector">
    <div class="panel column">
      <h2>Check your schedules</h2>
      <textarea id="paste" class="grow" spellcheck="false" aria-label="Text to check"
        placeholder="0 3 * * * /usr/local/bin/backup"></textarea>
      <div class="row">
        <select id="kind" aria-label="Kind of text">
          <option value="crontab">Crontab</option>
          <option value="github-actions">GitHub workflow</option>
          <option value="kubernetes">Kubernetes CronJob</option>
          <option value="systemd">systemd timer</option>
        </select>
        <button id="inspect" type="button">Check pasted text</button>
        <button id="loaded" type="button" hidden>Show loaded file</button>
      </div>
    </div>
    <div class="panel column" id="files">
      <p class="muted" id="no-results">Paste a crontab, workflow, CronJob or timer, then select
        Check pasted text. Results appear here.</p>
      <p id="verdict" hidden></p>
      <div class="seg" id="files-seg" hidden>
        <button type="button" data-pane="pane-problems">Problems</button>
        <button type="button" data-pane="pane-lanes">Next 24 hours</button>
      </div>
      <div class="pane" id="pane-problems" hidden><div class="paged">
        <ul id="problems" class="found"></ul></div></div>
      <div class="pane" id="pane-lanes" hidden>
        <p class="muted top">Amber marks jobs starting together; select a job to study it.</p>
        <div class="hours"><span>now</span><span>+6h</span><span>+12h</span><span>+18h</span>
          <span>+24h</span></div>
        <div class="paged"><div id="lanes"></div></div>
      </div>
    </div>
  </div>
</section>

<section class="view panel" id="view-insights" role="tabpanel"
  aria-labelledby="tab-insights">
  <p class="muted" id="no-stats">Check a file or pasted text in the Inspector to see when the
    load happens.</p>
  <div id="stats" hidden>
    <div class="tiles" id="tiles"></div>
    <div class="split">
      <div>
        <h2>Load by weekday and hour</h2>
        <div class="scroll"><svg id="load" viewBox="0 0 770 150" role="img"
          aria-label="Runs by weekday and hour"></svg></div>
        <h2>Starts by minute of the hour</h2>
        <svg id="minutes" viewBox="0 0 600 90" preserveAspectRatio="none" role="img"
          aria-label="Starts by minute of the hour"></svg>
        <div class="hours flat"><span>:00</span><span>:15</span><span>:30</span><span>:45</span>
          <span>:59</span></div>
      </div>
      <div>
        <h2>Busiest jobs</h2>
        <div class="paged"><div id="top-jobs"></div></div>
      </div>
    </div>
  </div>
</section>
</div>
</main>
<dialog id="help" aria-labelledby="help-title">
<div class="help-head">
  <h2 id="help-title">Help</h2>
  <button type="button" id="help-close">Close</button>
</div>
<div class="seg" id="help-seg">
  <button type="button" data-pane="help-syntax">Expressions</button>
  <button type="button" data-pane="help-use">Dashboard</button>
  <button type="button" data-pane="help-codes">Warnings</button>
  <button type="button" data-pane="help-more">Comments and commands</button>
</div>
<div class="help-body">
<div class="pane" id="help-syntax">
<p>Five fields, in this order: minute (0 to 59), hour (0 to 23), day of month (1 to 31),
month (1 to 12 or jan to dec), day of week (0 to 7 or sun to sat, where 0 and 7 are Sunday).</p>
<table>
<tr><th scope="row"><code>*</code></th><td>every value</td></tr>
<tr><th scope="row"><code>1,15</code></th><td>1 and 15</td></tr>
<tr><th scope="row"><code>9-17</code></th><td>9 through 17</td></tr>
<tr><th scope="row"><code>*/10</code></th><td>every 10th value, counted from the first</td></tr>
<tr><th scope="row"><code>@daily</code></th>
<td>shorthand, like @hourly, @weekly, @monthly, @yearly</td></tr>
</table>
</div>
<div class="pane" id="help-use" hidden>
<table>
<tr><th scope="row">Overview</th><td>what the expression means and when it runs next</td></tr>
<tr><th scope="row">Runs</th><td>upcoming runs, with calendar and CSV downloads</td></tr>
<tr><th scope="row">Year</th><td>which days it runs; select a day to see its runs</td></tr>
<tr><th scope="row">Inspector</th><td>check a crontab, workflow, CronJob or timer</td></tr>
<tr><th scope="row">Insights</th><td>where the load is, after checking something</td></tr>
<tr><th scope="row"><kbd>/</kbd></th><td>jump to the expression</td></tr>
<tr><th scope="row"><kbd>?</kbd></th><td>open this help</td></tr>
<tr><th scope="row">Arrow keys</th><td>move between tabs when one is selected</td></tr>
<tr><th scope="row"><kbd>Esc</kbd></th><td>close this help</td></tr>
</table>
<p>Nothing you paste is stored or run.</p>
</div>
<div class="pane" id="help-codes" hidden>
<div class="scroll paged"><table class="codes">
<thead><tr><th>Code</th><th>Meaning</th><th>What to do</th></tr></thead>
<tbody>
<tr id="help-dst-skipped" tabindex="-1"><th scope="row"><code>dst-skipped</code></th>
<td>The time does not exist on the night clocks jump forward.</td>
<td>Pick a time outside 01:00 to 03:00, or use UTC.</td></tr>
<tr id="help-dst-duplicate" tabindex="-1"><th scope="row"><code>dst-duplicate</code></th>
<td>The time happens twice when clocks fall back.</td>
<td>Pick a time outside 01:00 to 03:00, or use UTC.</td></tr>
<tr id="help-never-fires" tabindex="-1"><th scope="row"><code>never-fires</code></th>
<td>The date never exists, such as 31 February.</td>
<td>Fix the day or month.</td></tr>
<tr id="help-rare-date" tabindex="-1"><th scope="row"><code>rare-date</code></th>
<td>Some months are too short, so the job is skipped in them.</td>
<td>Use day 28 or earlier.</td></tr>
<tr id="help-leap-day" tabindex="-1"><th scope="row"><code>leap-day</code></th>
<td>Runs only on 29 February.</td>
<td>Use 28 February for a yearly job.</td></tr>
<tr id="help-uneven-step" tabindex="-1"><th scope="row"><code>uneven-step</code></th>
<td>The step does not divide evenly, so one gap is shorter.</td>
<td>Use a divisor such as */5, */6 or */10.</td></tr>
<tr id="help-day-or" tabindex="-1"><th scope="row"><code>day-or</code></th>
<td>Day of month and weekday are both set, so either one triggers it.</td>
<td>Leave one as *, or test the other in the command.</td></tr>
<tr id="help-overlap" tabindex="-1"><th scope="row"><code>overlap</code></th>
<td>Jobs start in the same minute.</td>
<td>Move one to the suggested minute.</td></tr>
<tr id="help-self-overlap" tabindex="-1"><th scope="row"><code>self-overlap</code></th>
<td>A job takes longer than the gap between its runs.</td>
<td>Run it less often, or lock it with flock.</td></tr>
<tr id="help-still-running" tabindex="-1"><th scope="row"><code>still-running</code></th>
<td>A job starts while a longer one is still running.</td>
<td>Start it later, or confirm they can run together.</td></tr>
<tr id="help-cmd-not-found" tabindex="-1"><th scope="row"><code>cmd-not-found</code></th>
<td>Cron has a short PATH and may not find this tool.</td>
<td>Use the full path, or set PATH.</td></tr>
<tr id="help-relative-path" tabindex="-1"><th scope="row"><code>relative-path</code></th>
<td>Cron starts in the home directory.</td>
<td>Use an absolute path, or cd first.</td></tr>
<tr id="help-sudo" tabindex="-1"><th scope="row"><code>sudo</code></th>
<td>There is nobody to type a password.</td>
<td>Use sudo -n, or the right user's crontab.</td></tr>
<tr id="help-no-output" tabindex="-1"><th scope="row"><code>no-output</code></th>
<td>Errors are thrown away with the output.</td>
<td>Append output to a log file.</td></tr>
<tr id="help-no-lock" tabindex="-1"><th scope="row"><code>no-lock</code></th>
<td>A frequent job can pile up if one run is slow.</td>
<td>Wrap it in flock -n.</td></tr>
<tr id="help-top-of-hour" tabindex="-1"><th scope="row"><code>top-of-hour</code></th>
<td>GitHub may delay or drop runs at minute 0.</td>
<td>Use another minute.</td></tr>
<tr id="help-crlf" tabindex="-1"><th scope="row"><code>crlf</code></th>
<td>Windows line endings can break commands.</td>
<td>Convert the file with dos2unix.</td></tr>
<tr id="help-crond-filename" tabindex="-1"><th scope="row"><code>crond-filename</code></th>
<td>Debian skips cron.d files with a dot in the name.</td>
<td>Rename the file.</td></tr>
<tr id="help-invalid" tabindex="-1"><th scope="row"><code>invalid</code></th>
<td>The line cannot be read.</td>
<td>Follow the message.</td></tr>
<tr id="help-note" tabindex="-1"><th scope="row"><code>note</code></th>
<td>A detail that may surprise you.</td>
<td>Read the message.</td></tr>
</tbody></table></div>
</div>
<div class="pane" id="help-more" hidden>
<h3>Comments you can add to a job</h3>
<p>Put these on the line above it.</p>
<pre># duration: 90m
# cronheron: ignore=overlap</pre>
<h3>Command line</h3>
<pre>cronheron explain "30 2 * * *" --tz America/New_York
cronheron check my.cron
cronheron stats my.cron
cronheron ui --file my.cron</pre>
</div>
</div>
</dialog>
"""

SCRIPT = r"""
"use strict";
const $ = (id) => document.getElementById(id);
const DAY = 86400000;
let report = null, selected = {}, sequence = 0, timer = 0, openField = -1;
let lastPaste = null, hasResults = false;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function svg(tag, attrs, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}
function button(text, cls, action) {
  const node = el("button", text, cls);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}
function stored(key, fallback) {
  try { return JSON.parse(localStorage.getItem("cronheron." + key)) ?? fallback; }
  catch (error) { return fallback; }
}
function store(key, value) {
  try { localStorage.setItem("cronheron." + key, JSON.stringify(value)); }
  catch (error) { /* storage is optional */ }
}
function pretty(iso) {
  const day = new Date(iso.slice(0, 10) + "T00:00:00Z")
    .toLocaleDateString("en", {weekday: "short", timeZone: "UTC"});
  return day + " " + iso.slice(0, 10) + " " + iso.slice(11, 16) + " " + iso.slice(16);
}
function span(ms, seconds) {
  if (ms < 0) return "past";
  const total = Math.floor(ms / 1000);
  const d = Math.floor(total / 86400), h = Math.floor(total % 86400 / 3600);
  const m = Math.floor(total % 3600 / 60), s = total % 60;
  const parts = d ? [d + "d", h + "h", m + "m"] : h ? [h + "h", m + "m"] : [m + "m"];
  if (seconds && !d) parts.push(String(s).padStart(2, "0") + "s");
  return parts.join(" ");
}
async function api(path, params, body) {
  // The online demo has no server: it runs the same Python in the browser.
  if (window.cronheronApi) return window.cronheronApi(path, params, body);
  const url = params ? path + "?" + new URLSearchParams(params) : path;
  const response = await fetch(url, body === undefined ? {} : {method: "POST",
    headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || response.statusText);
  return data;
}

/* Splits a list into pages that fit its box, so nothing is cut off mid-item. In the
   scrolling layout the box grows with its content and everything lands on one page. */
function pager(box, selector) {
  const bar = el("div", undefined, "pager"), info = el("span", "", "muted");
  let page = 0, starts = [0];
  const turn = (step) => { page += step; layout(); };
  const previous = button("Previous", "chip", () => turn(-1));
  const next = button("Next", "chip", () => turn(1));
  bar.append(previous, info, next);
  box.after(bar);
  function layout() {
    const items = [...box.querySelectorAll(selector)];
    for (const item of items) item.hidden = false;
    bar.style.visibility = "hidden";
    if (!box.clientHeight || !items.length) return;
    const boxes = items.map((item) => item.getBoundingClientRect());
    const room = box.clientHeight - (boxes[0].top - box.getBoundingClientRect().top);
    starts = [0];
    boxes.forEach((rect, i) => {
      const first = starts[starts.length - 1];
      if (i > first && rect.bottom - boxes[first].top > room + 1) starts.push(i);
    });
    page = Math.max(0, Math.min(page, starts.length - 1));
    const end = starts[page + 1] ?? items.length;
    items.forEach((item, i) => { item.hidden = i < starts[page] || i >= end; });
    bar.style.visibility = starts.length > 1 ? "visible" : "hidden";
    previous.disabled = page === 0;
    next.disabled = page === starts.length - 1;
    info.textContent = "Page " + (page + 1) + " of " + starts.length;
  }
  new ResizeObserver(layout).observe(box);
  return {
    reset() { page = 0; layout(); },
    reveal(item) {
      layout();
      const at = [...box.querySelectorAll(selector)].indexOf(item);
      page = starts.filter((start) => start <= at).length - 1;
      layout();
    },
  };
}
function showPane(group, id) {
  for (const tab of $(group).querySelectorAll("button")) {
    const on = tab.dataset.pane === id;
    tab.setAttribute("aria-pressed", String(on));
    $(tab.dataset.pane).hidden = !on;
  }
}
const pages = {
  then: pager($("then").parentElement, "li"),
  findings: pager($("findings").parentElement, "li"),
  runs: pager($("runs-box"), "tbody tr"),
  problems: pager($("problems").parentElement, "li"),
  lanes: pager($("lanes").parentElement, ".lane, h2, .none"),
  jobs: pager($("top-jobs").parentElement, ".meter"),
  codes: pager(document.querySelector("#help-codes .paged"), "tbody tr"),
};
for (const group of ["over-seg", "files-seg", "help-seg"]) {
  for (const tab of $(group).querySelectorAll("button")) {
    tab.addEventListener("click", () => showPane(group, tab.dataset.pane));
  }
}
showPane("over-seg", "pane-then");
showPane("help-seg", "help-syntax");

/* A "time until" cell that tick() keeps current. */
function untilNode(tag, iso, prefix) {
  const node = el(tag, prefix + span(Date.parse(iso) - Date.now()), "muted until");
  node.dataset.utc = iso;
  node.dataset.prefix = prefix;
  return node;
}

/* ---- expression, description and fields ---- */
const OPTIONS = [
  ["*", "*/5", "*/15", "*/30", "0", "30"],
  ["*", "*/2", "*/6", "0", "9", "9-17"],
  ["*", "1", "15", "1,15", "*/2"],
  ["*", "1", "1-6", "*/3", "12"],
  ["*", "1-5", "6,0", "1", "5"],
];
function setExpression(text) {
  $("expr").value = text;
  selected = {};
  refresh();
}
function renderOptions() {
  const box = $("options");
  box.hidden = openField < 0 || !report;
  box.replaceChildren();
  if (box.hidden) return;
  box.append(el("span", "Set " + report.fields[openField].name + " to", "muted"));
  for (const token of OPTIONS[openField]) {
    box.append(button(token, "chip", () => {
      const parts = report.normalized.split(" ");
      parts[openField] = token;
      setExpression(parts.join(" "));
    }));
  }
}
function renderFields() {
  const fields = report ? report.fields : [];
  $("fields").replaceChildren(...fields.map((field, index) => {
    const card = button(undefined, "field" + (index === openField ? " on" : ""), () => {
      openField = openField === index ? -1 : index;
      renderFields();
    });
    card.setAttribute("aria-expanded", String(index === openField));
    card.append(el("b", field.token), el("small", field.name + ": " + field.summary));
    card.title = "Change " + field.name;
    return card;
  }));
  renderOptions();
}
function findingItem(f, jump) {
  const cls = f.severity === "error" ? "red" : f.severity === "warning" ? "amber" : "muted";
  const li = el("li");
  const code = button(f.code, "badge " + cls, () => openHelp(f.code));
  code.title = "What does this mean?";
  li.append(code);
  li.append(document.createTextNode((f.line ? "line " + f.line + ": " : "") + f.message + " "));
  const date = /^\d{4}-\d\d-\d\d/.exec(f.message);
  if (jump && date) li.append(button("Show this date", "link", () => jumpTo(date[0])));
  return li;
}
function openHelp(code) {
  const help = $("help");
  if (!help.open) help.showModal();
  for (const row of help.querySelectorAll("tr.hit")) row.classList.remove("hit");
  const row = code && $("help-" + code);
  showPane("help-seg", row ? "help-codes" : "help-syntax");
  if (!row) return;
  row.classList.add("hit");
  pages.codes.reveal(row);
  row.focus();
}
function jumpTo(date) {
  const before = new Date(Date.parse(date + "T00:00:00Z") - DAY).toISOString().slice(0, 10);
  selected = {...selected, from: before};
  showView("runs");
  refresh();
}
function nextRun() {
  // After jumping to a date the list no longer starts now, so show no countdown.
  return report && !selected.from && report.runs.find((r) => r.status !== "skipped" &&
    Date.parse(r.utc) > Date.now());
}
function renderClocks() {
  const run = nextRun();
  $("next-box").hidden = !run;
  if (!run) {
    $("then").replaceChildren();
    return;
  }
  const later = report.runs.slice(report.runs.indexOf(run) + 1)
    .filter((r) => r.status !== "skipped").slice(0, 5);
  $("then").replaceChildren(...later.map((r) => {
    const item = el("li");
    item.append(el("span", "then " + pretty(r.local)),
      untilNode("span", r.utc, "in "));
    return item;
  }));
  pages.then.reset();
  const at = new Date(run.utc);
  const mine = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const zones = [...new Set([report.timezone, "UTC", mine, "Europe/London", "Asia/Tokyo"])];
  $("clocks").replaceChildren(...zones.slice(0, 4).map((zone) => {
    const box = el("div", undefined, "clock");
    let text;
    try {
      text = new Intl.DateTimeFormat("en", {timeZone: zone, weekday: "short", month: "short",
        day: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23"}).format(at);
    } catch (error) { text = "not supported by this browser"; }
    box.append(el("small", zone), el("span", text));
    return box;
  }));
}

/* ---- the dial ---- */
function polar(minuteOfDay, radius) {
  const angle = minuteOfDay / 1440 * 2 * Math.PI;
  return [Math.sin(angle) * radius, -Math.cos(angle) * radius];
}
function renderDial() {
  const dial = $("dial");
  dial.replaceChildren();
  const defs = svg("defs", {}), grad = svg("linearGradient", {id: "sweep", x1: 0, y1: 0,
    x2: 1, y2: 0});
  grad.append(svg("stop", {offset: 0, "stop-color": "#8b7cff", "stop-opacity": 0}),
    svg("stop", {offset: 1, "stop-color": "#8b7cff", "stop-opacity": 0.4}));
  defs.append(grad);
  dial.append(defs, svg("circle", {r: 124, class: "face"}));
  for (const r of [50, 80, 104]) dial.append(svg("circle", {r: r, class: "ring"}));
  for (let h = 0; h < 24; h += 3) {
    const [x, y] = polar(h * 60, 114);
    dial.append(svg("text", {x: x, y: y + 4, "text-anchor": "middle"},
      String(h).padStart(2, "0")));
  }
  const sweep = svg("g", {id: "sweep-hand"});
  sweep.append(svg("path", {d: "M0 0 L-52.9 -90.7 A105 105 0 0 1 0 -105 Z", class: "trail"}),
    svg("line", {x1: 0, y1: 0, x2: 0, y2: -105, class: "hand"}));
  dial.append(sweep);
  if (report) {
    for (const hour of report.hours) for (const minute of report.minutes) {
      const at = hour * 60 + minute;
      const [x1, y1] = polar(at, 84), [x2, y2] = polar(at, 102);
      const tick = svg("line", {x1: x1, y1: y1, x2: x2, y2: y2, class: "fire"});
      tick.style.animationDelay = (at / 1440 * 0.5) + "s";
      dial.append(tick);
    }
  }
  dial.append(svg("circle", {r: 44, class: "face"}),
    svg("text", {y: 5, "text-anchor": "middle", class: "big", id: "now"}, ""),
    svg("text", {y: 22, "text-anchor": "middle"}, "now"));
  const count = report ? report.hours.length * report.minutes.length : 0;
  $("dial-note").textContent = report ?
    count + (count === 1 ? " firing time" : " firing times") + " on each matching day" : "";
  tick();
}
function tick() {
  const zone = report ? report.timezone : "UTC";
  let now;
  try {
    now = new Intl.DateTimeFormat("en", {timeZone: zone, hour: "2-digit", minute: "2-digit",
      second: "2-digit", hourCycle: "h23"}).format(new Date());
  } catch (error) { now = new Date().toISOString().slice(11, 19); }
  const [h, m, s] = now.split(":").map(Number);
  if ($("now")) $("now").textContent = now.slice(0, 5);
  if ($("sweep-hand")) {
    $("sweep-hand").setAttribute("transform", "rotate(" + (h * 3600 + m * 60 + s) / 240 + ")");
  }
  for (const node of document.querySelectorAll(".until")) {
    const left = Date.parse(node.dataset.utc) - Date.now();
    node.textContent = (left < 0 ? "" : node.dataset.prefix) + span(left);
  }
  const run = nextRun();
  $("countdown").textContent = run ? span(Date.parse(run.utc) - Date.now(), true) : "";
  if (run && $("countdown").dataset.run !== run.utc) {
    $("countdown").dataset.run = run.utc;
    renderClocks();
  }
}

/* ---- runs ---- */
function renderTimeline() {
  const box = $("timeline"), runs = report ? report.runs : [];
  box.replaceChildren();
  if (!runs.length || !box.clientWidth) return;
  const width = box.clientWidth, pad = 12;
  const times = runs.map((run) => Date.parse(run.utc));
  const first = times[0], length = Math.max(times[times.length - 1] - first, 60000);
  const x = (t) => pad + (t - first) / length * (width - 2 * pad);
  box.append(svg("line", {x1: pad, x2: width - pad, y1: 46, y2: 46, class: "axis"}));
  const parts = width < 500 ? 2 : 4;
  for (let i = 0; i <= parts; i++) {
    const at = first + length * i / parts, long = length > 3 * DAY;
    box.append(svg("line", {x1: x(at), x2: x(at), y1: 12, y2: 70, class: "grid"}));
    box.append(svg("text", {x: x(at), y: 88,
      "text-anchor": i === 0 ? "start" : i === parts ? "end" : "middle"},
      new Date(at).toISOString().slice(long ? 0 : 5, long ? 10 : 16).replace("T", " ")));
  }
  runs.forEach((run, i) => {
    const flagged = run.status !== "normal" || run.overlaps.length;
    const cls = run.status === "skipped" ? "skipped" : flagged ? "warn" : "";
    const dot = svg("circle", {cx: x(times[i]), cy: run.status === "duplicate" ? 30 : 46,
      r: flagged ? 6 : 4, class: cls});
    dot.style.animationDelay = (i * 0.008) + "s";
    dot.append(svg("title", {}, pretty(run.local) + " (" + run.status + ")"));
    box.append(dot);
  });
}
function renderRuns() {
  const rows = report ? report.runs.map((run, i) => {
    const tr = el("tr", undefined, run.status);
    const local = pretty(run.local) + (run.status === "skipped" ? " (does not exist)" : "");
    tr.append(el("td", String(i + 1), "muted"), el("td", local),
      el("td", pretty(run.utc.slice(0, 16)), "muted"),
      untilNode("td", run.utc, ""));
    const flags = el("td");
    const badge = (text, cls) => flags.append(el("span", text, "badge " + cls));
    if (run.status === "skipped") badge("DST skip", "red");
    if (run.status === "duplicate") badge("DST duplicate", "amber");
    if (run.status === "ambiguous") badge("repeated hour (1st)", "amber");
    if (run.overlaps.length) badge("same time as line " + run.overlaps.join(", "), "amber");
    tr.append(flags);
    return tr;
  }) : [];
  $("runs").replaceChildren(...rows);
  $("from").hidden = !selected.from;
  $("from").textContent = "Showing from " + selected.from + " (back to now)";
  for (const id of ["ics", "csv", "copy-json"]) $(id).disabled = !report;
  renderTimeline();
}

/* ---- year view ---- */
async function renderYear() {
  const mine = sequence, box = $("year");
  if ($("view-calendar").hidden) return;
  if (!report) { box.replaceChildren(); return; }
  let data;
  try {
    const params = {expr: report.expression, tz: report.timezone};
    data = await api("/api/calendar", params);
  } catch (error) { box.replaceChildren(svg("text", {x: 0, y: 20}, error.message)); return; }
  if (mine !== sequence) return;
  box.replaceChildren();
  const most = Math.max(1, ...data.days.map((d) => d.count));
  let month = "", labelled = -3;
  data.days.forEach((day, i) => {
    const week = Math.floor(i / 7), x = 30 + week * 13.8, y = 18 + (i % 7) * 13.8;
    const name = new Date(day.date + "T00:00:00Z")
      .toLocaleDateString("en", {month: "short", timeZone: "UTC"});
    if (i % 7 === 0 && name !== month && week - labelled > 2) {
      box.append(svg("text", {x: x, y: 11}, name));
      month = name;
      labelled = week;
    }
    const level = day.count ? Math.max(1, Math.ceil(day.count / most * 4)) : 0;
    const label = day.date + ": " + day.count + (day.count === 1 ? " run" : " runs") +
      (day.dst ? ", a time is " + (day.dst === "skipped" ? "skipped" : "repeated") : "");
    const cell = svg("rect", {x: x, y: y, width: 11.5, height: 11.5, rx: 2.5,
      class: "l" + level + (day.dst ? " " + day.dst : ""), "data-date": day.date});
    cell.append(svg("title", {}, label));
    cell.addEventListener("click", () => jumpTo(day.date));
    box.append(cell);
  });
  for (const [row, name] of [[1, "Mon"], [3, "Wed"], [5, "Fri"]]) {
    box.append(svg("text", {x: 0, y: 27 + row * 13.8}, name));
  }
}

/* ---- main refresh ---- */
function remember(expression) {
  const list = [expression, ...stored("recent", []).filter((e) => e !== expression)].slice(0, 5);
  store("recent", list);
  renderRecent();
}
function renderRecent() {
  const list = stored("recent", []);
  $("recent").replaceChildren(...(list.length ? [el("span", "Recent", "muted")] : []),
    ...list.map((e) => button(String(e), "chip", () => setExpression(String(e)))));
}
let rememberTimer = 0;
async function refresh() {
  clearTimeout(timer);
  const mine = ++sequence;
  const expression = $("expr").value, zone = $("tz").value;
  writeAddress();
  let data = null, problem = "";
  try {
    data = await api("/api/explain", {expr: expression, tz: zone, ...selected});
  } catch (error) { problem = error.message; }
  if (mine !== sequence) return;
  report = data;
  $("desc").textContent = data ? data.description : problem;
  $("desc").className = "";
  void $("desc").offsetWidth;  // restart the entrance animation
  $("desc").className = data ? "fresh" : "error";
  $("expr").classList.toggle("bad", !data);
  $("findings").replaceChildren(...(data ? data.findings.map((f) => findingItem(f, true)) : []));
  const alerts = data ? data.findings.filter((f) => f.severity !== "info").length : 0;
  $("pip").hidden = !alerts;
  $("pip").textContent = String(alerts);
  delete $("countdown").dataset.run;
  $("over-seg").lastElementChild.textContent =
    "Warnings (" + (data ? data.findings.length : 0) + ")";
  showPane("over-seg", alerts ? "pane-findings" : "pane-then");
  renderFields();
  renderDial();
  renderClocks();
  renderRuns();
  renderYear();
  for (const list of [pages.then, pages.findings, pages.runs]) list.reset();
  clearTimeout(rememberTimer);
  if (data) rememberTimer = setTimeout(() => remember(data.expression), 1500);
}
function schedule() {
  clearTimeout(timer);
  timer = setTimeout(refresh, 250);
}

/* ---- inspector ---- */
function lanes(list, start) {
  const rows = [];
  const seen = new Map();
  for (const lane of list) for (const t of lane.times) seen.set(t, (seen.get(t) || 0) + 1);
  for (const lane of list) {
    const row = button(undefined, "lane", () => {
      if (!lane.cron) return;  // a timer rule that plain cron cannot express
      $("expr").value = lane.cron;
      $("tz").value = lane.timezone;
      selected = lane.path.startsWith("pasted ") ?
        {} : {file: lane.path, line: lane.line};
      for (const other of $("files").querySelectorAll(".lane.on")) other.classList.remove("on");
      row.classList.add("on");
      refresh();
      showView("overview");
      window.scrollTo(0, 0);
    });
    const label = el("span", "line " + lane.line + "  " + lane.expression + "  " + lane.command);
    label.title = lane.command + " (" + lane.timezone + ")";
    const track = svg("svg", {viewBox: "0 0 1000 22", preserveAspectRatio: "none"});
    for (const t of lane.times) {
      const clash = seen.get(t) > 1;
      const mark = svg("rect", {x: (Date.parse(t) - start) / DAY * 996, y: clash ? 1 : 5,
        width: 4, height: clash ? 20 : 12, class: clash ? "clash" : ""});
      mark.append(svg("title", {}, pretty(t.slice(0, 16)) + " UTC"));
      track.append(mark);
    }
    row.append(label, track);
    rows.push(row);
  }
  return rows;
}
function renderStats(data) {
  const stats = data.stats, all = data.files.flatMap((file) => file.findings);
  $("no-stats").hidden = true;
  $("stats").hidden = false;
  const count = (level) => all.filter((f) => f.severity === level).length;
  const tiles = [
    [stats.total_runs, "runs in " + stats.days + " days"],
    [stats.job_count, "jobs"],
    [stats.busiest ? stats.busiest.jobs : 0, stats.busiest ?
      "most starts at once, " + pretty(stats.busiest.local).slice(0, 20) : "starts at once"],
    [stats.shared_minutes, "minutes with 2+ starts"],
    [count("error") + " / " + count("warning"), "errors / warnings"],
  ];
  $("tiles").replaceChildren(...tiles.map(([value, label]) => {
    const tile = el("div", undefined, "clock");
    tile.append(el("b", String(value)), el("small", label));
    return tile;
  }));
  const load = $("load"), peak = Math.max(1, ...stats.grid.flat());
  load.replaceChildren();
  ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].forEach((name, day) => {
    load.append(svg("text", {x: 0, y: 27 + day * 18}, name));
    stats.grid[day].forEach((value, hour) => {
      const cell = svg("rect", {x: 36 + hour * 30.5, y: 16 + day * 18, width: 28, height: 15,
        rx: 3, "fill-opacity": value ? 0.2 + 0.8 * value / peak : 0.04});
      cell.append(svg("title", {}, name + " " + hour + ":00, " + value + " runs"));
      load.append(cell);
    });
  });
  for (let hour = 0; hour < 24; hour += 3) {
    load.append(svg("text", {x: 36 + hour * 30.5, y: 11}, String(hour).padStart(2, "0")));
  }
  const most = Math.max(1, ...stats.minute_of_hour);
  $("minutes").replaceChildren(...stats.minute_of_hour.map((value, minute) => {
    const height = value ? Math.max(3, value / most * 88) : 1;
    const bar = svg("rect", {x: minute * 10 + 1, y: 90 - height, width: 8, height: height});
    bar.append(svg("title", {}, ":" + String(minute).padStart(2, "0") + ", " + value));
    return bar;
  }));
  const top = stats.jobs.slice(0, 10), longest = Math.max(1, ...top.map((job) => job.runs));
  $("top-jobs").replaceChildren(...top.map((job) => {
    const row = el("div", undefined, "meter");
    const track = svg("svg", {viewBox: "0 0 100 10", preserveAspectRatio: "none"});
    track.append(svg("rect", {width: job.runs / longest * 100, height: 10, rx: 1}));
    row.append(el("span", "line " + job.line + "  " + job.command), track,
      el("span", String(job.runs), "muted"));
    return row;
  }));
}
function showReport(data) {
  renderStats(data);
  pages.jobs.reset();
  $("no-results").hidden = true;
  $("verdict").hidden = false;
  $("files-seg").hidden = false;
  $("verdict").textContent = (data.ok ? "No failing problems" : "Problems found") +
    " in the next " + data.days + " days";
  $("verdict").className = data.ok ? "ok" : "red";
  const problems = [], rows = [];
  let total = 0;
  for (const file of data.files) {
    const title = el("li");
    title.append(el("h2", file.path + " (" + file.kind + ")"));
    problems.push(title, ...file.findings.map((f) => findingItem(f, false)));
    total += file.findings.length;
    const mine = data.agenda.filter((lane) => lane.path === file.path);
    if (data.files.length > 1) rows.push(el("h2", file.path));
    rows.push(...(mine.length ? lanes(mine, Date.parse(data.from)) :
      [el("p", "No scheduled jobs found.", "muted none")]));
  }
  $("problems").replaceChildren(...problems);
  $("lanes").replaceChildren(...rows);
  $("files-seg").firstElementChild.textContent = "Problems (" + total + ")";
  showPane("files-seg", total ? "pane-problems" : "pane-lanes");
  pages.problems.reset();
  pages.lanes.reset();
}
async function inspect(pasted) {
  if (pasted) {
    lastPaste = {text: $("paste").value.replace(/\n?$/, "\n"), kind: $("kind").value};
  } else {
    lastPaste = null;
  }
  return showLast();
}
async function showLast() {
  hasResults = true;
  try {
    showReport(lastPaste ? await api("/api/inspect", null, {...lastPaste, tz: $("tz").value}) :
      await api("/api/file", {tz: $("tz").value}));
  } catch (error) {
    $("verdict").hidden = false;
    $("verdict").textContent = error.message;
    $("verdict").className = "red";
    $("no-results").hidden = true;
    $("files-seg").hidden = true;
    $("pane-problems").hidden = true;
    $("pane-lanes").hidden = true;
    $("stats").hidden = true;
    $("no-stats").hidden = false;
  }
}

/* ---- export ---- */
function download(name, type, text) {
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([text], {type: type}));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
function ics() {
  const stamp = (t) => new Date(t).toISOString().replace(/[-:]|\.\d{3}/g, "");
  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//cronheron//EN"];
  report.runs.filter((r) => r.status !== "skipped").forEach((run, i) => {
    lines.push("BEGIN:VEVENT", "UID:" + stamp(run.utc) + "-" + i + "@cronheron",
      "DTSTAMP:" + stamp(Date.now()), "DTSTART:" + stamp(run.utc), "DURATION:PT1M",
      "SUMMARY:cron " + report.normalized, "END:VEVENT");
  });
  lines.push("END:VCALENDAR", "");
  download("cronheron.ics", "text/calendar", lines.join("\r\n"));
}
function csv() {
  const rows = report.runs.map((r) => [r.local, r.utc, r.status].join(","));
  download("cronheron.csv", "text/csv", ["local,utc,status", ...rows, ""].join("\n"));
}
async function copy(target, text) {
  const label = target.dataset.label || target.textContent;
  target.dataset.label = label;
  try { await navigator.clipboard.writeText(text); target.textContent = "Copied"; }
  catch (error) { target.textContent = "Copy failed"; }
  setTimeout(() => { target.textContent = label; }, 1200);
}

/* ---- tabs, theme and wiring ---- */
function writeAddress() {
  const open = document.querySelector("nav [aria-selected=true]");
  history.replaceState(null, "", "#" + new URLSearchParams(
    {expr: $("expr").value, tz: $("tz").value, tab: open ? open.dataset.view : "overview"}));
}
function showView(name) {
  for (const tab of document.querySelectorAll("nav [role=tab]")) {
    const on = tab.dataset.view === name;
    tab.setAttribute("aria-selected", String(on));
    tab.tabIndex = on ? 0 : -1;
    $("view-" + tab.dataset.view).hidden = !on;
    if (on) {
      $("ink").style.width = tab.offsetWidth + "px";
      $("ink").style.translate = tab.offsetLeft + "px";
    }
  }
  if ($("tz").value) writeAddress();
  if (name === "runs") renderTimeline();
  if (name === "calendar") renderYear();
}
function setTheme(name) {
  document.documentElement.dataset.theme = name;
  // The icon shows the theme you will switch to: a moon in light, a sun in dark.
  const icon = svg("svg", {viewBox: "0 0 24 24", "aria-hidden": "true"});
  if (name === "light") {
    icon.append(svg("path", {d: "M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z"}));
  } else {
    icon.append(svg("circle", {cx: 12, cy: 12, r: 4}), svg("path", {d: "M12 2v2M12 20v2" +
      "M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M19 5l-1.4 1.4M6.4 17.6L5 19"}));
  }
  const label = name === "light" ? "Switch to dark theme" : "Switch to light theme";
  $("theme").replaceChildren(icon);
  $("theme").title = label;
  $("theme").setAttribute("aria-label", label);
}
for (const tab of document.querySelectorAll("nav [role=tab]")) {
  tab.addEventListener("click", () => showView(tab.dataset.view));
  tab.addEventListener("keydown", (event) => {
    const step = {ArrowRight: 1, ArrowLeft: -1}[event.key];
    if (!step) return;
    const tabs = [...document.querySelectorAll("nav [role=tab]")];
    const next = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length];
    showView(next.dataset.view);
    next.focus();
  });
}
$("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
  setTheme(next);
  store("theme", next);
});
$("expr").addEventListener("input", () => { selected = {}; schedule(); });
$("tz").addEventListener("change", () => {
  delete selected.from;
  refresh();
  if (hasResults) showLast();  // re-check the same source in the new zone
});
$("my-tz").addEventListener("click", () => {
  $("tz").value = Intl.DateTimeFormat().resolvedOptions().timeZone;
  $("tz").dispatchEvent(new Event("change"));
});
$("copy-cron").addEventListener("click", (e) => copy(e.target, $("expr").value.trim()));
$("copy-json").addEventListener("click", (e) => copy(e.target, JSON.stringify(report, null, 2)));
$("share").addEventListener("click", (e) => copy(e.target, location.href));
$("from").addEventListener("click", () => { delete selected.from; refresh(); });
$("ics").addEventListener("click", ics);
$("csv").addEventListener("click", csv);
$("inspect").addEventListener("click", () => inspect(true));
$("loaded").addEventListener("click", () => inspect(false));
for (const preset of ["*/5 * * * *", "@hourly", "30 2 * * *", "0 9 * * 1-5", "0 0 31 2 *"]) {
  $("presets").append(button(preset, "chip", () => setExpression(preset)));
}
$("help-open").addEventListener("click", () => openHelp());
$("help-close").addEventListener("click", () => $("help").close());
$("help").addEventListener("click", (event) => {
  if (event.target === $("help")) $("help").close();  // a click on the backdrop
});
document.addEventListener("keydown", (event) => {
  if ($("help").open) return;
  if (event.key === "?" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
    event.preventDefault();
    openHelp();
  }
  if (event.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
    event.preventDefault();
    $("expr").select();
  }
});
const still = window.matchMedia("(prefers-reduced-motion: reduce)");
$("dial").parentElement.addEventListener("pointermove", (event) => {
  if (still.matches || event.pointerType !== "mouse") return;
  const box = event.currentTarget.getBoundingClientRect();
  const x = (event.clientX - box.left) / box.width - 0.5;
  const y = (event.clientY - box.top) / box.height - 0.5;
  $("dial").style.transform = "rotateX(" + (-y * 14) + "deg) rotateY(" + (x * 14) + "deg)";
});
$("dial").parentElement.addEventListener("pointerleave", () => {
  $("dial").style.transform = "";
});
window.addEventListener("resize", () => {
  renderTimeline();
  showView(document.querySelector("nav [aria-selected=true]").dataset.view);
});
setInterval(tick, 1000);

(async () => {
  setTheme(stored("theme",
    window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"));
  renderRecent();
  const wanted = new URLSearchParams(location.hash.slice(1)).get("tab");
  showView($("view-" + wanted) ? wanted : "overview");
  let meta;
  try { meta = await api("/api/meta"); }
  catch (error) { $("desc").textContent = error.message; return; }
  const saved = new URLSearchParams(location.hash.slice(1));
  $("tz").value = saved.get("tz") || meta.timezone;
  if (saved.get("expr")) $("expr").value = saved.get("expr");
  $("zones").replaceChildren(...meta.timezones.map((zone) => {
    const option = el("option");
    option.value = zone;
    return option;
  }));
  $("loaded").hidden = !meta.file;
  if (meta.file) inspect(false);
  refresh();
})();
"""

PAGE: str = (
    '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    '<link rel="icon" href="__ICON__">\n<title>cronheron</title>\n'
    f'<style nonce="__NONCE__">{STYLE}</style>\n</head>\n<body>{BODY}'
    f'<script nonce="__NONCE__">{SCRIPT}</script>\n</body>\n</html>\n'
)
PAGE = PAGE.replace("__MARK__", MARK).replace("__ICON__", ICON)
