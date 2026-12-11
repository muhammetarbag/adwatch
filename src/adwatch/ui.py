"""The register, as one HTML document.

Inline CSS and JS on purpose: the package ships no front-end build, no webfonts
and no CDN, so the surface works on a laptop with the network unplugged.
"""

from __future__ import annotations

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>adwatch — airworthiness register</title>
<style>
:root {
  /* arbgraphite: the lab-deck palette, translated for a register */
  --paper:#0B121D; --surface:#101C2A; --sunken:#0A1019; --raised:#142131;
  --ink:#E1E9F2; --ink-2:#B6C6D6; --ink-3:#8A9DB4;
  --rule:#26364A; --rule-soft:#1C2B3D; --rule-strong:#33475D;
  --stamp:#65D9ED; --stamp-soft:#14303C;
  --ok:#83DAB5; --signal:#EEB96C; --signal-bg:#2A2113; --alarm:#FB8691;
  --hover:#16273A; --focus:#65D9ED;
  --sans: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --mono: "JetBrains Mono", "JetBrainsMono Nerd Font", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  --rail: 268px; --drawer: 468px;
  color-scheme: dark;
}
@media (prefers-color-scheme: light) {
  :root:not([data-theme="dark"]) {
    --paper:#EEF3F7; --surface:#FFFFFF; --sunken:#E7EEF3; --raised:#F4F9FB;
    --ink:#0C1620; --ink-2:#33475A; --ink-3:#4C6376;
    --rule:#CBD8E2; --rule-soft:#DEE7EE; --rule-strong:#B6C6D2;
    --stamp:#0B6E8A; --stamp-soft:#D7EDF3;
    --ok:#0B6B4F; --signal:#8A5300; --signal-bg:#F6E9D6; --alarm:#A61B2F;
    --hover:#F0F6F9; --focus:#0B6E8A;
    color-scheme: light;
  }
}
:root[data-theme="light"] {
  --paper:#EEF3F7; --surface:#FFFFFF; --sunken:#E7EEF3; --raised:#F4F9FB;
  --ink:#0C1620; --ink-2:#33475A; --ink-3:#4C6376;
  --rule:#CBD8E2; --rule-soft:#DEE7EE; --rule-strong:#B6C6D2;
  --stamp:#0B6E8A; --stamp-soft:#D7EDF3;
  --ok:#0B6B4F; --signal:#8A5300; --signal-bg:#F6E9D6; --alarm:#A61B2F;
  --hover:#F0F6F9; --focus:#0B6E8A;
  color-scheme: light;
}

* { box-sizing: border-box; }
html, body { height: 100%; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font: 0.8125rem/1.5 var(--sans);
  -webkit-font-smoothing: antialiased;
  display: grid;
  grid-template-rows: 58px minmax(0, 1fr);
  overflow: hidden;
}
::selection { background: color-mix(in srgb, var(--stamp) 26%, transparent); }
:focus-visible { outline: 2px solid var(--focus); outline-offset: 1px; }
a { color: var(--stamp); text-underline-offset: 2px; }
* { scrollbar-width: thin; scrollbar-color: var(--rule-strong) transparent; }
*::-webkit-scrollbar { width: 10px; height: 10px; }
*::-webkit-scrollbar-thumb { background: var(--rule-strong); border-radius: 6px; border: 3px solid var(--surface); }

/* every structural label in the deck is mono, uppercase and tracked */
.eyebrow, .field > label, .chips > legend, thead th, .legend, .rail footer strong, .drawer h4 {
  font-family: var(--mono);
  font-size: 0.6875rem;
  font-weight: 500;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ink-3);
}

/* title block */
header {
  grid-row: 1;
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 0 18px;
  background: var(--surface);
  border-bottom: 1px solid var(--rule);
  position: relative;
}
header::after {
  /* the deck's hairline accent: one lit segment under the wordmark */
  content: "";
  position: absolute; left: 0; right: 0; bottom: -1px; height: 1px;
  background: linear-gradient(90deg, var(--stamp) 0 132px, var(--rule) 132px 100%);
  opacity: 0.55;
}
.wordmark {
  font-size: 0.9375rem; font-weight: 650; letter-spacing: -0.015em;
  display: flex; align-items: baseline; gap: 10px;
}
.wordmark b { font-weight: 650; }
.wordmark span {
  font-family: var(--mono); font-size: 0.6875rem; font-weight: 500;
  letter-spacing: 0.14em; text-transform: uppercase; color: var(--ink-3);
}
.mirror {
  margin: 0 0 0 auto; display: flex; align-items: center; gap: 10px;
  font-family: var(--mono); font-size: 0.6875rem; letter-spacing: 0.02em;
  color: var(--ink-3); font-variant-numeric: tabular-nums;
  border: 1px solid var(--rule); border-radius: 999px; padding: 5px 13px;
  background: var(--raised);
}
.mirror b { font-weight: 600; color: var(--ink); }
.mirror .split { color: var(--ink-3); }
.mirror > span:first-child { display: inline-flex; align-items: center; gap: 7px; }
.mirror > span:first-child::before {
  content: ""; width: 6px; height: 6px; border-radius: 50%;
  background: var(--ok); box-shadow: 0 0 0 3px color-mix(in srgb, var(--ok) 18%, transparent);
}
.mirror > span + span { border-left: 1px solid var(--rule); padding-left: 10px; }
.icon-button {
  font: 500 0.6875rem/1 var(--mono); letter-spacing: 0.1em; text-transform: uppercase;
  color: var(--ink-2);
  background: var(--raised); border: 1px solid var(--rule);
  border-radius: 999px; padding: 7px 14px; cursor: pointer;
  transition: background 90ms ease, color 90ms ease, border-color 90ms ease;
}
.icon-button:hover { background: var(--hover); color: var(--ink); border-color: var(--rule-strong); }

/* shell */
main { grid-row: 2; display: grid; grid-template-columns: var(--rail) minmax(0, 1fr) 0; min-height: 0; }
main[data-detail="true"] { grid-template-columns: var(--rail) minmax(0, 1fr) var(--drawer); }

/* rail */
.rail {
  background: var(--sunken);
  border-right: 1px solid var(--rule);
  padding: 16px 16px 22px;
  overflow-y: auto;
  display: flex; flex-direction: column; gap: 14px;
}
.field { display: flex; flex-direction: column; gap: 6px; }
.field > label, .chips > legend { padding: 0; }
input[type="text"], input[type="date"], input[type="search"] {
  font: 0.8125rem/1 var(--mono);
  color: var(--ink); background: var(--surface);
  border: 1px solid var(--rule); border-radius: 5px;
  height: 34px; padding: 0 10px; width: 100%;
  caret-color: var(--stamp);
  transition: border-color 90ms ease, background 90ms ease;
}
input[type="date"] { font-size: 0.75rem; }
input::placeholder { color: var(--ink-3); }
input:hover { border-color: var(--rule-strong); }
input:focus { border-color: var(--stamp); outline: 2px solid var(--focus); outline-offset: 1px; background: var(--raised); }
.chips { display: flex; gap: 6px; margin: 0; padding: 0; border: 0; flex-wrap: wrap; }
.chips button {
  font: 500 0.6875rem/1 var(--mono); letter-spacing: 0.08em; color: var(--ink-2);
  background: var(--surface); border: 1px solid var(--rule);
  border-radius: 4px; padding: 7px 10px; cursor: pointer;
  transition: background 90ms ease, color 90ms ease, border-color 90ms ease;
}
.chips button:hover { background: var(--hover); color: var(--ink); border-color: var(--rule-strong); }
.chips button[aria-pressed="true"] {
  background: var(--stamp-soft); border-color: var(--stamp); color: var(--stamp);
}
.check { display: flex; align-items: center; gap: 8px; font-size: 0.75rem; color: var(--ink-2); }
.check input { accent-color: var(--stamp); width: 14px; height: 14px; }
.check:has(input:disabled) { color: var(--ink-3); }
.rail details { display: flex; flex-direction: column; gap: 14px; flex: 1; }
.rail details > summary { display: none; }
.rail footer {
  margin-top: auto; padding-top: 14px; border-top: 1px solid var(--rule-soft);
  font-size: 0.6875rem; line-height: 1.6; color: var(--ink-3);
}
.rail .hint {
  font-family: var(--mono); font-size: 0.6875rem; color: var(--ink-2);
  border: 1px solid var(--rule); border-radius: 3px; padding: 1px 5px;
}

/* register */
.register { display: flex; flex-direction: column; min-width: 0; min-height: 0; background: var(--surface); }
.toolbar {
  display: flex; align-items: baseline; gap: 16px;
  padding: 13px 18px; border-bottom: 1px solid var(--rule);
  flex-wrap: wrap;
}
.count { margin: 0; font-family: var(--mono); font-size: 0.6875rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--ink-3); }
.count b { color: var(--ink); font-weight: 600; font-size: 0.8125rem; letter-spacing: 0.04em; }
.count .summary {
  font-family: var(--mono); font-size: 0.6875rem; letter-spacing: 0.1em; text-transform: uppercase;
  color: var(--ink-3); padding-left: 12px; margin-left: 4px; border-left: 1px solid var(--rule);
}
.toolbar:has(#count:empty) .eyebrow { display: none; }
.legend { margin: 0 0 0 auto; display: flex; gap: 18px; }
.legend b { font-family: var(--mono); color: var(--stamp); font-weight: 600; font-size: 0.75rem; }

.tablewrap { overflow: auto; min-height: 0; flex: 1; }
table { border-collapse: collapse; width: 100%; table-layout: fixed; }
caption { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
thead th:nth-child(1) { width: 140px; }
thead th:nth-child(2) { width: 32px; }
thead th:nth-child(3) { width: 58px; }
thead th:nth-child(4) { width: 108px; }
thead th:nth-child(5) { width: 158px; }
thead th:nth-child(6) { width: 214px; }
thead th {
  position: sticky; top: 0; z-index: 1;
  background: var(--sunken);
  text-align: left; padding: 9px 10px;
  border-bottom: 1px solid var(--rule-strong);
  white-space: nowrap;
}
tbody td {
  padding: 0 10px; height: 34px;
  border-bottom: 1px solid var(--rule-soft);
  font-size: 0.8125rem; color: var(--ink);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
tbody tr { cursor: pointer; transition: background 90ms ease; }
tbody tr:hover { background: var(--hover); }
tbody tr:focus-visible { outline: 2px solid var(--focus); outline-offset: -2px; }
tbody tr[aria-selected="true"] {
  background: var(--stamp-soft);
  box-shadow: inset 2px 0 0 var(--stamp);
}
td.num { font-family: var(--mono); font-variant-numeric: tabular-nums; font-size: 0.75rem; color: var(--ink); }
td.mark { text-align: center; font-family: var(--mono); color: var(--stamp); font-size: 0.75rem; }
td.cls {
  font-family: var(--mono); font-size: 0.6875rem; letter-spacing: 0.08em;
  color: var(--ink-2);
}
td.cls span {
  display: inline-block; border: 1px solid var(--rule); border-radius: 3px; padding: 1px 5px;
  background: var(--raised);
}
td.date { font-family: var(--mono); font-variant-numeric: tabular-nums; font-size: 0.6875rem; color: var(--ink-3); }
td.holder { color: var(--ink-2); font-size: 0.75rem; }
td.subject { color: var(--ink); }
td.num sup.rev {
  margin-left: 5px;
  font-size: 0.5625rem;
  letter-spacing: 0.06em;
  color: var(--stamp);
  vertical-align: 1px;
}
td.cls.draft, td.cls.draft span { color: var(--ink-3); }
td.cls.draft span { border-style: dashed; }
#d-summary {
  margin: 0 0 14px;
  font-size: 0.8125rem;
  line-height: 1.55;
  color: var(--ink-2);
  max-height: 9.5em;
  overflow: auto;
}
#d-state { margin: 0 0 14px; font-family: var(--mono); font-size: 0.6875rem; letter-spacing: 0.04em; text-transform: uppercase; color: var(--signal); }
.due {
  display: inline-block; margin-left: 7px; padding: 2px 6px;
  font: 500 0.6875rem/1.3 var(--mono); letter-spacing: 0.1em; text-transform: uppercase;
  border-radius: 3px; border: 1px solid color-mix(in srgb, var(--signal) 45%, transparent);
  background: var(--signal-bg); color: var(--signal);
}
.skeleton td { color: transparent; }
.skeleton .bar { display: block; height: 8px; border-radius: 2px; background: var(--rule); opacity: 0.6; }

.status { padding: 30px 18px; color: var(--ink-2); font-size: 0.8125rem; max-width: 66ch; }
#status[data-kind="teach"] { min-height: 52vh; display: flex; flex-direction: column; justify-content: center; padding-left: 42px; }
.status h2 { margin: 0 0 8px; font-size: 1rem; font-weight: 650; letter-spacing: -0.01em; color: var(--ink); }
.status p { margin: 0 0 12px; }
.status code {
  font-family: var(--mono); font-size: 0.6875rem; background: var(--raised);
  border: 1px solid var(--rule); padding: 2px 6px; border-radius: 3px; color: var(--ink-2);
}
.examples { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 14px; }
.examples button {
  font: 500 0.6875rem/1 var(--mono); letter-spacing: 0.06em; color: var(--stamp);
  background: var(--raised); border: 1px solid var(--rule); border-radius: 4px;
  padding: 8px 11px; cursor: pointer;
}
.examples button:hover { background: var(--stamp-soft); border-color: var(--stamp); }
.more { padding: 14px 18px; border-top: 1px solid var(--rule-soft); }
.more button {
  font: 500 0.6875rem/1 var(--mono); letter-spacing: 0.08em; text-transform: uppercase;
  color: var(--ink-2); background: var(--raised);
  border: 1px solid var(--rule); border-radius: 4px; padding: 8px 12px; cursor: pointer;
}
.more button:hover { background: var(--hover); color: var(--ink); }

/* detail panel: a column of the shell, not an overlay, so the list stays readable */
.drawer {
  grid-column: 3;
  min-width: 0; height: 100%; min-height: 0; overflow: hidden;
  background: var(--panel, var(--surface)); border-left: 1px solid var(--rule);
  display: flex; flex-direction: column;
  transform: translateX(6px);
  transition: transform 140ms cubic-bezier(0.2, 0.7, 0.2, 1);
}
main[data-detail="true"] .drawer { transform: none; }
.drawer > * { min-width: var(--drawer); }
.drawer header {
  display: flex; align-items: center; gap: 10px;
  padding: 14px 16px; border-bottom: 1px solid var(--rule); background: var(--raised);
}
.drawer header::after { display: none; }
.drawer .number { font-family: var(--mono); font-size: 0.875rem; font-weight: 600; letter-spacing: -0.01em; }
.drawer .class-tag {
  font-family: var(--mono); font-size: 0.6875rem; letter-spacing: 0.14em; text-transform: uppercase;
  color: var(--stamp); border: 1px solid color-mix(in srgb, var(--stamp) 40%, transparent);
  background: var(--stamp-soft); border-radius: 3px; padding: 3px 6px;
}
.drawer .close { margin-left: auto; }
.drawer .body { overflow-y: auto; flex: 1; padding: 2px 18px 26px; }
main:not([data-detail="true"]) .drawer { visibility: hidden; }
.drawer h3 { margin: 18px 0 6px; font-size: 0.9375rem; font-weight: 650; line-height: 1.4; letter-spacing: -0.01em; }
.drawer h4 { margin: 22px 0 8px; }
.drawer dl {
  display: grid; grid-template-columns: 92px 1fr; gap: 0 12px; margin: 18px 0 0;
  border-top: 1px solid var(--rule-soft);
}
.drawer dt {
  font-family: var(--mono); font-size: 0.6875rem; letter-spacing: 0.12em; text-transform: uppercase;
  color: var(--ink-3); padding: 10px 0; border-bottom: 1px solid var(--rule-soft);
}
.drawer dd {
  margin: 0; color: var(--ink); font-variant-numeric: tabular-nums; font-size: 0.8125rem;
  padding: 8px 0; border-bottom: 1px solid var(--rule-soft);
}
.drawer dd.mono { font-family: var(--mono); font-size: 0.8125rem; }
.drawer .chips { gap: 5px; }
.drawer .chips .more-models {
  font: 500 0.6875rem/1.5 var(--mono); letter-spacing: 0.06em; color: var(--stamp); cursor: pointer;
  background: transparent; border: 1px dashed color-mix(in srgb, var(--stamp) 40%, transparent);
  border-radius: 3px; padding: 2px 7px;
}
.drawer .chips span {
  font: 0.6875rem/1.5 var(--mono); color: var(--ink-2);
  border: 1px solid var(--rule); border-radius: 3px; padding: 2px 6px; background: var(--raised);
}
.drawer .docs { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 7px; }
.drawer .docs a { font-family: var(--mono); font-size: 0.6875rem; word-break: break-all; color: var(--stamp); }
.caveat {
  margin: 22px 0 0; padding: 12px 0 0; border-top: 1px solid var(--rule-soft);
  font-size: 0.6875rem; color: var(--ink-3); line-height: 1.6;
}
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }

@media (min-width: 1181px) {
  /* the record is open: give its subject the room the list does not need */
  main[data-detail="true"] thead th:nth-child(4),
  main[data-detail="true"] tbody td:nth-child(4),
  main[data-detail="true"] thead th:nth-child(6),
  main[data-detail="true"] tbody td:nth-child(6) { display: none; }
}
@media (max-width: 1120px) { :root { --rail: 236px; } thead th:nth-child(6), tbody td:nth-child(6) { display: none; } }
@media (max-width: 940px) {
  thead th:nth-child(4), tbody td:nth-child(4) { display: none; }
  .legend { display: none; }
}
@media (max-width: 1180px) {
  /* too narrow for a side-by-side master/detail: the record gets the register */
  main[data-detail="true"] { grid-template-columns: var(--rail) minmax(0, 1fr) 0; }
  .drawer {
    position: fixed; top: 58px; right: 0; bottom: 0; left: var(--rail); width: auto;
    border-left: 1px solid var(--rule);
    z-index: 5;
  }
  main[data-detail="true"] .drawer { visibility: visible; }
  .drawer > * { min-width: 0; }
}
@media (max-width: 860px) {
  /* one column, and the page scrolls instead of two nested scroll areas */
  body { display: block; height: auto; overflow: auto; }
  header {
    position: sticky; top: 0; z-index: 10; flex-wrap: wrap; height: auto;
    min-height: 58px; padding: 11px 16px; gap: 10px;
  }
  .mirror { order: 3; width: 100%; margin: 0; flex-wrap: wrap; gap: 8px; border-radius: 8px; }
  .mirror > span + span { border-left: 0; padding-left: 0; }
  main { display: block; }
  .rail { border-right: 0; border-bottom: 1px solid var(--rule); overflow: visible; padding: 4px 16px 18px; }
  .rail details { flex: 0 0 auto; gap: 12px; }
  .rail details > summary {
    display: flex; justify-content: space-between; align-items: center;
    font-family: var(--mono); font-size: 0.6875rem; letter-spacing: 0.14em; text-transform: uppercase;
    color: var(--ink-2);
    padding: 13px 0; cursor: pointer; list-style: none;
  }
  .rail details > summary::-webkit-details-marker { display: none; }
  .rail details > summary::after { content: "show"; font-size: 0.6875rem; color: var(--stamp); letter-spacing: 0.06em; }
  .rail details[open] > summary::after { content: "hide"; }
  .rail details[open] > summary { border-bottom: 1px solid var(--rule); margin-bottom: 14px; }
  .register { min-height: 70vh; }
  .tablewrap { overflow-x: auto; }
  .drawer {
    position: fixed; inset: 0; left: 0; top: 0; width: auto;
    z-index: 30; border-left: 0; transform: none;
    background: var(--surface);
  }
  .drawer > header { position: sticky; top: 0; z-index: 1; }
  .drawer .close { min-height: 40px; padding: 0 18px; }
  .drawer .body { padding-bottom: 40px; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
</head>
<body>
<header>
  <div class="wordmark"><b>adwatch</b><span>// airworthiness register</span></div>
  <dl class="mirror" id="mirror" aria-live="polite"></dl>
  <button class="icon-button" id="theme" type="button">dark</button>
</header>

<main>
  <aside class="rail">
    <details id="rail-disclosure" open>
    <summary>Filters</summary>
    <form id="filters" autocomplete="off">
      <div class="field" style="margin-bottom:14px">
        <label for="model">Type designation</label>
        <input id="model" name="model" type="text" placeholder="A320-214" spellcheck="false" inputmode="text">
      </div>
      <div class="field" style="margin-bottom:14px">
        <label for="holder">Approval holder</label>
        <input id="holder" name="holder" type="text" placeholder="AIRBUS" spellcheck="false">
      </div>
      <div class="field" style="margin-bottom:14px">
        <label for="q">Any word</label>
        <input id="q" name="q" type="search" placeholder="landing gear" spellcheck="false">
      </div>
      <fieldset class="chips" id="classes" style="margin-bottom:14px">
        <legend style="width:100%;margin-bottom:6px">Class</legend>
        <button type="button" data-class="AD" aria-pressed="false">AD</button>
        <button type="button" data-class="EAD" aria-pressed="false">EAD</button>
        <button type="button" data-class="ADR" aria-pressed="false">ADR</button>
        <button type="button" data-class="PAD" aria-pressed="false">PAD</button>
      </fieldset>
      <div class="field" style="margin-bottom:10px">
        <label for="since">Issued since</label>
        <input id="since" name="since" type="date">
      </div>
      <div class="field" style="margin-bottom:12px">
        <label for="due_before">Effective by</label>
        <input id="due_before" name="due_before" type="date">
      </div>
      <label class="check" style="margin-bottom:8px">
        <input id="exact" name="exact" type="checkbox" disabled>
        Exact type only
      </label>
      <label class="check" style="margin-bottom:16px">
        <input id="proposed" name="proposed" type="checkbox">
        Include proposed
      </label>
      <button class="icon-button" type="reset">Reset filters</button>
    </form>
    <footer>
      Model-level match only. Each row points at the publication; confirming serial
      number, mod state and embodiment is the reader's job.
      <br><br>
      <span class="hint">/</span> to search · <span class="hint">t</span> to switch theme
    </footer>
    </details>
  </aside>

  <section class="register">
    <div class="toolbar">
      <span class="eyebrow">Register //</span>
      <p class="count" id="count" aria-live="polite"></p>
      <p class="legend">
        <span title="Published for this exact type designation"><b>=</b> this type</span>
        <span title="Published for a family label that covers this type"><b>~</b> family</span>
      </p>
    </div>
    <div class="tablewrap" id="tablewrap">
      <table id="register">
        <caption>Airworthiness directives matching the current query, newest issue date first.</caption>
        <thead>
          <tr>
            <th scope="col">Publication</th>
            <th scope="col"><span class="sr-only">Match</span></th>
            <th scope="col">Class</th>
            <th scope="col">Issued</th>
            <th scope="col">Effective</th>
            <th scope="col">Holder</th>
            <th scope="col">Subject</th>
          </tr>
        </thead>
        <tbody id="rows"></tbody>
      </table>
      <div class="status" id="status" aria-live="polite"></div>
      <div class="more" id="more" hidden><button type="button" id="more-button">Load 50 more</button></div>
    </div>
  </section>

<aside class="drawer" id="drawer" data-open="false" aria-hidden="true" aria-label="Directive detail">
  <header>
    <span class="number" id="d-number"></span>
    <span class="class-tag" id="d-class"></span>
    <button class="icon-button close" type="button" id="d-close"
            title="Close the record and go back to the filters" aria-label="Close the record">Close</button>
  </header>
  <div class="body">
    <h3 id="d-subject"></h3>
    <p id="d-state" hidden></p>
    <p id="d-summary" hidden></p>
    <dl>
      <dt>Holder</dt><dd id="d-holder"></dd>
      <dt>Issued</dt><dd class="mono" id="d-issued"></dd>
      <dt>Effective</dt><dd class="mono" id="d-effective"></dd>
      <dt>Match</dt><dd class="mono" id="d-match"></dd>
    </dl>
    <h4 class="eyebrow">Designations</h4>
    <div class="chips" id="d-models"></div>
    <h4 class="eyebrow">Documents</h4>
    <ul class="docs" id="d-docs"></ul>
    <p class="caveat">Model-level match. This row says the publication is written for the
    type; it does not say the aircraft conforms. Verify serial number, mod state and
    embodiment against the published directive before acting on it.</p>
  </div>
</aside>
</main>

<script>
const fmt = new Intl.NumberFormat("en-US");
const $ = (id) => document.getElementById(id);
const rowsEl = $("rows"), statusEl = $("status"), countEl = $("count"), moreEl = $("more");
const state = { classes: new Set(), offset: 0, total: 0, model: "", open: null, inflight: null, mirror: 0 };

/* theme: follow the system until the reader chooses */
const root = document.documentElement;
const saved = localStorage.getItem("adwatch-theme");
const applyTheme = (mode) => {
  root.dataset.theme = mode;
  $("theme").textContent = mode === "dark" ? "light" : "dark";
  $("theme").setAttribute("aria-label", "Switch to " + (mode === "dark" ? "light" : "dark") + " theme");
};
const systemDark = matchMedia("(prefers-color-scheme: dark)");
let themeChosen = Boolean(saved);
applyTheme(saved || (systemDark.matches ? "dark" : "light"));
systemDark.addEventListener("change", (event) => {
  if (!themeChosen) applyTheme(event.matches ? "dark" : "light");
});
$("theme").addEventListener("click", () => {
  const next = root.dataset.theme === "dark" ? "light" : "dark";
  localStorage.setItem("adwatch-theme", next);
  themeChosen = true;
  applyTheme(next);
});

/* mirror title block */
async function loadStats() {
  const data = await api("/api/stats");
  const parts = [
    "<span><b>" + fmt.format(data.directives) + "</b> directives</span>",
  ];
  const origins = Object.entries(data.origins || {});
  if (origins.length) {
    parts.push('<span class="split">' + origins.map(([k, v]) => k + " " + fmt.format(v)).join(" · ") + "</span>");
  }
  if (data.synced_at) {
    parts.push("<span>synced " + data.synced_at.slice(0, 10) + "</span>");
  }
  state.mirror = data.directives;
  $("mirror").innerHTML = parts.join("");
  const pending = document.getElementById("mirror-count");
  if (pending) pending.textContent = fmt.format(data.directives);
  if (!data.directives) {
    showStatus("mirror-empty");
  }
}

async function api(path, signal) {
  const response = await fetch(path, { signal });
  const body = await response.json().catch(() => ({ error: response.statusText }));
  if (!response.ok) throw new Error(body.error || response.statusText);
  return body;
}

function queryString(offset) {
  const p = new URLSearchParams();
  if ($("model").value.trim()) p.set("model", $("model").value.trim());
  if ($("holder").value.trim()) p.set("holder", $("holder").value.trim());
  if (state.classes.size) p.set("class", [...state.classes].join(","));
  if ($("since").value) p.set("since", $("since").value);
  if ($("due_before").value) p.set("due_before", $("due_before").value);
  if ($("exact").checked) p.set("exact", "1");
  if ($("q").value.trim()) p.set("q", $("q").value.trim());
  if ($("proposed").checked) p.set("proposed", "1");
  p.set("limit", "50");
  p.set("offset", String(offset));
  return p.toString();
}

const today = new Date(); today.setHours(0, 0, 0, 0);
function dueChip(iso) {
  if (!iso) return null;
  const days = Math.round((new Date(iso + "T00:00:00") - today) / 86400000);
  if (days < 0 || days > 30) return null;
  const span = document.createElement("span");
  span.className = "due";
  span.textContent = days === 0 ? "today" : days + " d";
  span.title = "Effective " + iso;
  return span;
}

function rowFor(d) {
  const tr = document.createElement("tr");
  tr.tabIndex = 0;
  tr.dataset.key = d.class_number;
  tr.setAttribute("role", "row");
  const cells = [
    ["num", d.class_number],
    ["mark", d.match === "exact" ? "=" : d.match === "family" ? "~" : ""],
    ["cls", d.class],
    ["date", d.issue_date || "—"],
    ["date", d.effective_date || "—"],
    ["holder", d.holder],
    ["subject", d.subject],
  ];
  cells.forEach(([cls, text], index) => {
    const td = document.createElement("td");
    td.className = cls;
    td.title = text;
    if (index === 2) {
      const tag = document.createElement("span");
      tag.textContent = text;
      td.append(tag);
      if (d.in_force === false) {
        td.classList.add("draft");
        td.title = "Not in force: proposed or under review";
      }
    } else {
      td.textContent = text;
    }
    if (index === 0 && d.revision) {
      const rev = document.createElement("sup");
      rev.className = "rev";
      rev.textContent = "R" + d.revision;
      td.append(rev);
    }
    tr.append(td);
    if (index === 4) {
      const chip = dueChip(d.effective_date);
      if (chip) td.append(chip);
    }
  });
  const open = () => openDirective(d.class_number);
  tr.addEventListener("click", open);
  tr.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open(); }
    if (event.key === "ArrowDown") { event.preventDefault(); tr.nextElementSibling?.focus(); }
    if (event.key === "ArrowUp") { event.preventDefault(); tr.previousElementSibling?.focus(); }
  });
  return tr;
}

function skeleton(count) {
  rowsEl.replaceChildren();
  for (let i = 0; i < count; i++) {
    const tr = document.createElement("tr");
    tr.className = "skeleton";
    for (let c = 0; c < 7; c++) {
      const td = document.createElement("td");
      const bar = document.createElement("span");
      bar.className = "bar";
      bar.style.width = (c === 6 ? 60 : 40 + ((c * 13) % 40)) + "%";
      td.append(bar);
      tr.append(td);
    }
    rowsEl.append(tr);
  }
}

function showStatus(kind, data) {
  statusEl.replaceChildren();
  statusEl.dataset.kind = kind;
  const box = document.createElement("div");
  if (kind === "empty-query") {
    statusEl.dataset.kind = "teach";
    box.innerHTML = "<p class='eyebrow'>Start</p><h2>Start with a type designation</h2>"
      + "<p>Lookup is local and instant. The mirror holds <span id='mirror-count'></span> publications from EASA and the FAA.</p>";
    const examples = document.createElement("div");
    examples.className = "examples";
    for (const example of ["A320-214", "B737-800", "TRENT 1000"]) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = example;
      button.addEventListener("click", () => { $("model").value = example; state.offset = 0; load(); });
      examples.append(button);
    }
    box.append(examples);
  } else if (kind === "no-match") {
    box.innerHTML = "<h2>No publication matches</h2>"
      + "<p>Try the family designation instead of the variant (<code>A320</code> rather than <code>A320-214</code>), drop the holder, or widen the date window.</p>";
  } else if (kind === "mirror-empty") {
    box.innerHTML = "<h2>The mirror is empty</h2>"
      + "<p>Run <code>adwatch update --source all</code> once, then reload this page.</p>";
  } else if (kind === "error") {
    box.innerHTML = "<h2>That query failed</h2><p></p>";
    box.querySelector("p").textContent = data;
  }
  statusEl.append(box);
  const mirrorCount = box.querySelector("#mirror-count");
  if (mirrorCount) mirrorCount.textContent = fmt.format(state.mirror);
}

function hasFilters() {
  const model = $("model").value.trim();
  return Boolean(
    model || $("holder").value.trim() || state.classes.size
    || $("since").value || $("due_before").value || (model && $("exact").checked)
    || $("q").value.trim()
  );
}

function syncExact() {
  const exact = $("exact");
  const wanted = exact.checked;
  exact.disabled = !$("model").value.trim();
  if (exact.disabled) exact.checked = false;
  return wanted !== exact.checked;
}

function syncUrl() {
  const p = new URLSearchParams();
  if ($("model").value.trim()) p.set("model", $("model").value.trim());
  if ($("holder").value.trim()) p.set("holder", $("holder").value.trim());
  if (state.classes.size) p.set("class", [...state.classes].sort().join(","));
  if ($("since").value) p.set("since", $("since").value);
  if ($("due_before").value) p.set("due_before", $("due_before").value);
  if ($("exact").checked) p.set("exact", "1");
  if ($("q").value.trim()) p.set("q", $("q").value.trim());
  if ($("proposed").checked) p.set("proposed", "1");
  const query = p.toString();
  const fragment = state.open ? "#" + encodeURIComponent(state.open) : "";
  history.replaceState(null, "", (query ? "?" + query : location.pathname) + fragment);
}

async function load({ append = false } = {}) {
  if (!hasFilters()) {
    state.inflight?.abort();
    rowsEl.replaceChildren();
    countEl.replaceChildren();
    moreEl.hidden = true;
    showStatus("empty-query");
    return;
  }
  state.inflight?.abort();
  const controller = new AbortController();
  state.inflight = controller;
  if (!append) { skeleton(6); moreEl.hidden = true; }
  try {
    const data = await api("/api/search?" + queryString(state.offset), controller.signal);
    if (!append) rowsEl.replaceChildren();
    for (const directive of data.results) {
      const row = rowFor(directive);
      if (state.open === directive.class_number) row.setAttribute("aria-selected", "true");
      rowsEl.append(row);
    }
    state.total = data.total;
    state.model = $("model").value.trim();
    statusEl.replaceChildren();
    statusEl.dataset.kind = "";
    const total = document.createElement("span");
    total.innerHTML = "<b>" + fmt.format(data.total) + "</b> directive" + (data.total === 1 ? "" : "s");
    countEl.replaceChildren(total);
    const summary = document.createElement("span");
    summary.className = "summary";
    summary.textContent = data.total ? data.summary : "";
    countEl.append(summary);
    if (!data.total) {
      showStatus(data.summary === "everything" ? "empty-query" : "no-match");
    }
    const shown = data.offset + data.results.length;
    moreEl.hidden = shown >= data.total;
    $("more-button").textContent = "Load " + fmt.format(Math.min(50, data.total - shown)) + " more";
  } catch (error) {
    if (error.name === "AbortError") return;
    rowsEl.replaceChildren();
    countEl.replaceChildren();
    showStatus("error", error.message);
  }
}

async function openDirective(classNumber) {
  const drawer = $("drawer");
  try {
    const model = $("model").value.trim();
    const context = model ? "?model=" + encodeURIComponent(model) : "";
    const d = await api("/api/directive/" + encodeURIComponent(classNumber) + context);
    $("d-number").textContent = d.class_number;
    $("d-class").textContent = d.class;
    $("d-subject").textContent = d.subject;
    const stateLine = $("d-state");
    const notes = [];
    if (d.in_force === false) notes.push("not in force");
    if (d.revision) notes.push("revision " + d.revision + " of " + d.base_number);
    if (d.superseded_by) notes.push("superseded by " + d.superseded_by);
    stateLine.textContent = notes.join(" · ");
    stateLine.hidden = !notes.length;
    const summary = $("d-summary");
    summary.textContent = d.summary || "";
    summary.hidden = !d.summary;
    $("d-holder").textContent = d.holder;
    $("d-issued").textContent = d.issue_date || "—";
    $("d-effective").textContent = d.effective_date || "—";
    $("d-match").textContent = d.match === "exact" ? "= published for this type" : d.match === "family" ? "~ family label covers it" : "—";
    const models = $("d-models");
    models.replaceChildren();
    const shown = d.models.slice(0, 12);
    for (const model of shown) {
      const chip = document.createElement("span");
      chip.textContent = model;
      models.append(chip);
    }
    if (d.models.length > shown.length) {
      const rest = document.createElement("button");
      rest.type = "button";
      rest.className = "more-models";
      rest.textContent = "+" + (d.models.length - shown.length) + " more";
      rest.addEventListener("click", () => {
        for (const model of d.models.slice(shown.length)) {
          const chip = document.createElement("span");
          chip.textContent = model;
          models.append(chip);
        }
        rest.remove();
      });
      models.append(rest);
    }
    const docs = $("d-docs");
    docs.replaceChildren();
    if (!d.documents.length) {
      const empty = document.createElement("li");
      empty.textContent = "No document link published for this record.";
      empty.style.color = "var(--ink-3)";
      docs.append(empty);
    }
    for (const url of d.documents) {
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = url; a.textContent = url.replace(/^https?:\/\//, ""); a.target = "_blank"; a.rel = "noreferrer";
      li.append(a); docs.append(li);
    }
    drawer.dataset.open = "true";
    drawer.setAttribute("aria-hidden", "false");
    document.querySelector("main").dataset.detail = "true";
    state.open = classNumber;
    history.replaceState(null, "", location.pathname + location.search + "#" + encodeURIComponent(classNumber));
    for (const row of rowsEl.querySelectorAll("tr")) {
      row.setAttribute("aria-selected", String(row.dataset.key === classNumber));
    }
    $("d-close").focus();
  } catch (error) {
    showStatus("error", error.message);
  }
}

function closeDirective() {
  const drawer = $("drawer");
  drawer.dataset.open = "false";
  drawer.setAttribute("aria-hidden", "true");
  document.querySelector("main").dataset.detail = "false";
  for (const row of rowsEl.querySelectorAll("tr")) row.setAttribute("aria-selected", "false");
  const previous = state.open && rowsEl.querySelector('tr[data-key="' + CSS.escape(state.open) + '"]');
  state.open = null;
  history.replaceState(null, "", location.pathname + location.search);
  previous?.focus();
}

$("d-close").addEventListener("click", closeDirective);
document.addEventListener("keydown", (event) => {
  const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName);
  if (event.key === "Escape" && $("drawer").dataset.open === "true") { closeDirective(); return; }
  if (typing) return;
  if (event.key === "/") {
    event.preventDefault();
    // "/" always means "search something else", so it gives the record back first
    if ($("drawer").dataset.open === "true") closeDirective();
    const rail = $("rail-disclosure");
    if (rail && !rail.open) rail.open = true;
    $("model").focus();
    $("model").select();
  }
  if (event.key === "t") { $("theme").click(); }
});

let debounce;
const requery = () => {
  state.offset = 0;
  syncUrl();
  clearTimeout(debounce);
  debounce = setTimeout(load, 140);
};
$("model").addEventListener("input", () => {
  syncExact();
  requery();
});
$("holder").addEventListener("input", requery);
$("q").addEventListener("input", requery);
$("proposed").addEventListener("change", requery);
$("since").addEventListener("change", requery);
$("due_before").addEventListener("change", requery);
$("exact").addEventListener("change", requery);
$("classes").addEventListener("click", (event) => {
  const button = event.target.closest("button[data-class]");
  if (!button) return;
  const name = button.dataset.class;
  if (state.classes.has(name)) state.classes.delete(name); else state.classes.add(name);
  button.setAttribute("aria-pressed", String(state.classes.has(name)));
  requery();
});
$("filters").addEventListener("reset", () => {
  state.classes.clear();
  $("q").value = "";
  $("proposed").checked = false;
  for (const button of document.querySelectorAll("#classes button")) button.setAttribute("aria-pressed", "false");
  setTimeout(() => { state.offset = 0; load(); }, 0);
});
$("more-button").addEventListener("click", () => { state.offset += 50; load({ append: true }); });

/* boot from the URL so a query is a shareable link */
const initial = new URLSearchParams(location.search);
for (const key of ["model", "holder", "q", "since", "due_before"]) {
  const value = initial.get(key);
  if (value) $(key).value = value;
}
if (initial.get("class")) {
  for (const name of initial.get("class").split(",")) {
    const upper = name.trim().toUpperCase();
    const button = document.querySelector('#classes button[data-class="' + upper + '"]');
    if (button) { state.classes.add(upper); button.setAttribute("aria-pressed", "true"); }
  }
}
if (initial.get("exact") && $("model").value.trim()) $("exact").checked = true;
if (initial.get("proposed")) $("proposed").checked = true;
syncExact();
const urlTheme = initial.get("theme");
if (urlTheme === "dark" || urlTheme === "light") {
  applyTheme(urlTheme);
  themeChosen = true;
}
if (matchMedia("(max-width: 860px)").matches) $("rail-disclosure").open = false;

loadStats().catch(() => showStatus("error", "The surface cannot reach its own API."));
load();
if (location.hash.length > 1) openDirective(decodeURIComponent(location.hash.slice(1)));
</script>
</body>
</html>
"""
