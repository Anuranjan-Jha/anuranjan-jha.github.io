/* Privacy-first visitor counter. All analytics requests require explicit local consent. */
(() => {
  'use strict';
  const base = __BASE__;
  const KEY = 'academic-analytics-consent:v1';
  const allow = document.getElementById('analytics-allow');
  const decline = document.getElementById('analytics-decline');
  const status = document.getElementById('analytics-status');
  const blocked = () => navigator.globalPrivacyControl === true ||
    ['1','yes'].includes(navigator.doNotTrack) ||
    ['1','yes'].includes(window.doNotTrack);
  const configured = Boolean(base) && location.hostname === 'anuranjan-jha.github.io';
  let storageFailed = false;
  function choice() {
    try { return localStorage.getItem(KEY); }
    catch (_) { storageFailed = true; return null; }
  }
  function permitted() { return configured && !blocked() && !storageFailed && choice() === 'allow'; }

  let controller = null, timer = null, recorded = false, box = null, number = null;
  function createCounter() {
    if (box) return;
    box = document.createElement('aside');
    box.id = 'academic-site-visits';
    box.hidden = true;
    box.setAttribute('aria-label','Recorded website visits');
    const label = document.createElement('span');
    label.textContent = 'Site visits: ';
    number = document.createElement('strong');
    box.append(label, number);
    box.title = 'Aggregate opt-in visits; not unique people. Counts may be delayed.';
    const style = document.createElement('style');
    style.textContent = '#academic-site-visits:not([hidden]){position:fixed;bottom:12px;right:12px;z-index:20;background:var(--acad-surface,#fff);color:var(--acad-text,#243449);border:1px solid var(--acad-border,#d6dce6);border-radius:8px;padding:7px 11px;font:12px/1.4 system-ui,sans-serif;box-shadow:0 2px 10px #0001} @media(max-width:640px){#academic-site-visits:not([hidden]){position:static;margin:12px auto;width:max-content;max-width:95%;box-shadow:none}} @media print{#academic-site-visits{display:none!important}}';
    document.head.appendChild(style);
    document.body.appendChild(box);
  }
  function stop() {
    if (controller) controller.abort();
    controller = null;
    if (timer !== null) clearInterval(timer);
    timer = null;
    if (box) box.hidden = true;
  }
  async function refresh(active) {
    if (controller !== active || !permitted()) { if (controller === active) stop(); return; }
    try {
      const r = await fetch(base + '/counter/TOTAL.json', {
        credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-store', signal: active.signal
      });
      if (!r.ok) return;
      const result = await r.json();
      // A revoked preference must never make a late network response visible.
      if (controller !== active || !permitted()) return;
      const count = String(result.count ?? '');
      if (!/^\d[\d,.\s]*$/.test(count) || count.length > 32) return;
      number.textContent = count;
      box.hidden = false;
    } catch (_) { /* Analytics failure cannot affect the academic pages. */ }
  }
  function start() {
    if (controller || !permitted()) return;
    createCounter();
    const active = new AbortController();
    controller = active;
    if (!recorded) {
      recorded = true;
      const path = location.pathname.replace(/\/index\.html$/, '/');
      // This is the documented tracking-pixel endpoint, requested without cookies.
      fetch(base + '/count?p=' + encodeURIComponent(path), {
        mode: 'no-cors', credentials: 'omit', referrerPolicy: 'no-referrer',
        cache: 'no-store', signal: active.signal
      }).catch(() => {});
    }
    refresh(active);
    timer = setInterval(() => { if (!document.hidden) refresh(active); }, 15 * 60 * 1000);
  }
  function sync() {
    const saved = choice();
    const enabled = permitted();
    if (allow) { allow.disabled = !configured || blocked() || storageFailed; allow.setAttribute('aria-pressed',String(enabled)); }
    if (decline) { decline.disabled = storageFailed; decline.setAttribute('aria-pressed',String(!enabled)); }
    if (status) status.textContent = storageFailed ? 'Local preference storage is unavailable. Analytics remains off.' :
      blocked() ? 'Analytics is off because your browser sends a privacy signal.' :
      !configured ? 'Analytics is unavailable on this page.' :
      enabled ? 'Analytics allowed on this browser. You can withdraw permission at any time.' :
      saved === 'decline' ? 'Analytics declined. No visitor-count requests are sent.' :
      'Analytics is off until you explicitly allow it.';
    if (enabled) start(); else stop();
  }
  function setChoice(value) {
    try { localStorage.setItem(KEY, value); storageFailed = false; }
    catch (_) { storageFailed = true; }
    sync();
  }
  if (allow) allow.addEventListener('click', () => { if (configured && !blocked() && !storageFailed) setChoice('allow'); });
  if (decline) decline.addEventListener('click', () => setChoice('decline'));
  window.addEventListener('storage', e => { if (e.key === KEY || e.key === null) sync(); });
  window.addEventListener('pageshow', sync);
  document.addEventListener('visibilitychange', sync);
  sync();
})();
