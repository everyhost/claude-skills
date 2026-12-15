#!/usr/bin/env node
// screens.mjs - screenshots at phone, tablet and desktop widths, plus two checks.
//
//   node screens.mjs --url https://example.co.uk/ --out site-refine/baseline/screens --name home
//        [--sizes 390x844,820x1180,1440x900] [--no-full] [--check-text locked-home.json] [--audit]
//
// Writes <name>-<width>-fold.png (what you see without scrolling) and <name>-<width>-full.png
// (the whole page). --check-text takes a JSON list of locked passages and records, at every
// width, whether each one is visible, folded away in a closed <details> (fine), hidden (not
// allowed) or missing. --audit runs phone checks: tap targets under 44px, body text under
// 16px, and whether a call to action shows without scrolling.
//
// Uses your installed Google Chrome in a throwaway profile, so your own Chrome is untouched.
// No packages needed (Node 22 or newer).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

function parseArgs(argv) {
  const a = { sizes: '390x844,820x1180,1440x900', full: true, audit: false };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--no-full') a.full = false;
    else if (k === '--audit') a.audit = true;
    else if (k.startsWith('--')) a[k.slice(2).replace(/-(.)/g, (_, c) => c.toUpperCase())] = argv[++i];
  }
  if (!a.url || !a.out || !a.name) {
    console.error('usage: node screens.mjs --url URL --out DIR --name NAME [--sizes 390x844,1440x900] [--no-full] [--check-text FILE] [--audit]');
    process.exit(2);
  }
  return a;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const IPHONE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
const IPAD_UA = 'Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';

class CDP {
  constructor(url) { this.url = url; this.id = 0; this.pending = new Map(); this.listeners = []; }
  open() {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.url);
      this.ws.onopen = resolve;
      this.ws.onerror = (e) => reject(new Error('could not connect to Chrome: ' + (e.message || e.type)));
      this.ws.onmessage = (m) => {
        const d = JSON.parse(m.data);
        if (d.id && this.pending.has(d.id)) {
          const { res, rej } = this.pending.get(d.id);
          this.pending.delete(d.id);
          d.error ? rej(new Error(d.error.message)) : res(d.result);
        } else if (d.method) for (const l of this.listeners) l(d);
      };
    });
  }
  send(method, params = {}, sessionId) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params, sessionId }));
    return new Promise((res, rej) => this.pending.set(id, { res, rej }));
  }
  waitFor(method, sessionId, timeout = 45000) {
    return new Promise((resolve) => {
      const done = (v) => { clearTimeout(t); this.listeners = this.listeners.filter((x) => x !== l); resolve(v); };
      const l = (d) => { if (d.method === method && (!sessionId || d.sessionId === sessionId)) done(d.params); };
      const t = setTimeout(() => done(null), timeout);
      this.listeners.push(l);
    });
  }
}

async function launchChrome() {
  const bin = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  if (!fs.existsSync(bin)) throw new Error('Chrome not found at ' + bin + ' (set CHROME_PATH)');
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'site-refine-chrome-'));
  const proc = spawn(bin, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
    '--no-first-run', '--no-default-browser-check', '--hide-scrollbars', '--mute-audio',
    '--disable-extensions', 'about:blank'], { stdio: 'ignore' });
  const portFile = path.join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 100 && !fs.existsSync(portFile); i++) await sleep(100);
  await sleep(200);
  const [port, wsPath] = fs.readFileSync(portFile, 'utf8').trim().split('\n');
  return { proc, profile, wsUrl: `ws://127.0.0.1:${port}${wsPath}` };
}

// Runs inside the page: where is each locked passage, and can a visitor see it?
function textCheck(locked) {
  const squash = (s) => (s || '').toLowerCase().replace(/[^a-z0-9£%]+/g, '');
  const els = [...document.querySelectorAll('p,li,dd,dt,blockquote,td,th,figcaption,summary,h1,h2,h3,h4,h5,h6,label,a,button,span,div,section,article')];
  const texts = els.map((e) => squash(e.textContent));
  return locked.map((t) => {
    const want = squash(t).slice(0, 300);
    let best = -1;
    for (let i = 0; i < els.length; i++) if (texts[i].includes(want) && (best < 0 || texts[i].length < texts[best].length)) best = i;
    if (best < 0) return { text: t.slice(0, 100), state: 'missing' };
    const el = els[best];
    const closed = el.closest('details:not([open])');
    if (closed && !el.closest('summary')) return { text: t.slice(0, 100), state: 'collapsed' };
    const visible = el.checkVisibility ? el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) : el.getClientRects().length > 0;
    return { text: t.slice(0, 100), state: visible ? 'visible' : 'hidden' };
  });
}

// Runs inside the page on phone widths.
// Runs in the page: page length and words a visitor sees without opening "read more".
function pageFacts() {
  const H = document.documentElement.scrollHeight;
  let shown = 0, folded = 0;
  const skip = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'SVG']);
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const el = n.parentElement;
    if (!el || skip.has(el.tagName.toUpperCase())) continue;
    const t = n.textContent.trim();
    if (!t) continue;
    const words = t.split(/\s+/).length;
    const inClosed = el.closest('details:not([open])') && !el.closest('summary');
    if (inClosed) { folded += words; continue; }
    if (el.checkVisibility && !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
    shown += words;
  }
  return { page_height: H, viewport_height: innerHeight, screens: +(H / innerHeight).toFixed(1),
           words_shown: shown, words_folded: folded, images: document.images.length };
}

function phoneAudit() {
  const vis = (e) => (e.checkVisibility ? e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) : e.getClientRects().length > 0);
  const out = { tap_targets_under_44px: [], text_under_16px: [], cta_without_scrolling: false, cta_found: '' };
  const seen = new Set();
  for (const el of document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,[role=button],summary')) {
    if (!vis(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) continue;                       // 1px traps and empty elements
    if (r.right <= 0 || r.left >= innerWidth) continue;               // parked off-screen (spam traps)
    if (el.closest('[aria-hidden="true"]')) continue;                 // hidden from visitors
    if (el.tabIndex === -1 && el.matches('input,textarea,select')) continue; // spam-trap fields
    const block = el.closest('p,li,dd,td,blockquote');
    const inRunningText = el.tagName === 'A' && block && block.textContent.trim().length > el.textContent.trim().length + 20;
    if (inRunningText) continue; // links inside a sentence are exempt
    if (r.width < 44 || r.height < 44) {
      const label = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 40);
      const key = label + Math.round(r.width) + 'x' + Math.round(r.height);
      if (!seen.has(key)) { seen.add(key); out.tap_targets_under_44px.push({ label, width: Math.round(r.width), height: Math.round(r.height) }); }
    }
  }
  for (const el of document.querySelectorAll('p,li,dd,td,blockquote')) {
    if (!vis(el)) continue;
    const txt = (el.innerText || '').trim();
    const px = parseFloat(getComputedStyle(el).fontSize);
    if (txt.split(/\s+/).length >= 8 && px < 16) out.text_under_16px.push({ text: txt.slice(0, 50), px });
  }
  out.text_under_16px = out.text_under_16px.slice(0, 30);
  const re = /(quote|call|phone|book|buy|shop|order|contact|enquir|get started|start|talk|speak|request|sign up|join|try|free|demo|visit|directions)/i;
  for (const e of document.querySelectorAll('a[href],button')) {
    if (!vis(e) || !re.test(e.innerText || e.getAttribute('aria-label') || '')) continue;
    const r = e.getBoundingClientRect();
    if (r.width && r.top >= 0 && r.bottom <= innerHeight) { out.cta_without_scrolling = true; out.cta_found = (e.innerText || '').trim().slice(0, 40); break; }
  }
  return out;
}

async function main() {
  const a = parseArgs(process.argv.slice(2));
  fs.mkdirSync(a.out, { recursive: true });
  const locked = a.checkText ? JSON.parse(fs.readFileSync(a.checkText, 'utf8')) : null;
  const sizes = a.sizes.split(',').map((s) => s.split('x').map(Number));
  const chrome = await launchChrome();
  const cdp = new CDP(chrome.wsUrl);
  const written = [];
  try {
    await cdp.open();
    for (const [w, h] of sizes) {
      const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
      const { sessionId: s } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
      const mobile = w < 1024;
      const dpr = w < 768 ? 3 : w < 1024 ? 2 : 1;
      await cdp.send('Page.enable', {}, s);
      await cdp.send('Runtime.enable', {}, s);
      await cdp.send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: dpr, mobile }, s);
      if (mobile) {
        await cdp.send('Emulation.setUserAgentOverride', { userAgent: w < 768 ? IPHONE_UA : IPAD_UA }, s);
        await cdp.send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 }, s);
      }
      const loaded = cdp.waitFor('Page.loadEventFired', s);
      const nav = await cdp.send('Page.navigate', { url: a.url }, s);
      if (nav.errorText) throw new Error('could not open ' + a.url + ': ' + nav.errorText);
      await loaded;
      await sleep(1200);
      // scroll down and back so lazy images and scroll effects load
      await cdp.send('Runtime.evaluate', { awaitPromise: true, expression: `(async () => {
        const step = innerHeight * 0.8;
        for (let y = 0; y < document.documentElement.scrollHeight && y < 40000; y += step) { scrollTo(0, y); await new Promise(r => setTimeout(r, 120)); }
        scrollTo(0, 0); await new Promise(r => setTimeout(r, 800)); })()` }, s);
      const base = path.join(a.out, `${a.name}-${w}`);
      const fold = await cdp.send('Page.captureScreenshot', { format: 'png' }, s);
      fs.writeFileSync(base + '-fold.png', Buffer.from(fold.data, 'base64'));
      written.push(base + '-fold.png');
      if (a.full) {
        const m = await cdp.send('Page.getLayoutMetrics', {}, s);
        const fullH = Math.min(Math.ceil(m.cssContentSize.height), 15000);
        const shot = await cdp.send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true,
          clip: { x: 0, y: 0, width: w, height: fullH, scale: 1 / dpr } }, s);
        fs.writeFileSync(base + '-full.png', Buffer.from(shot.data, 'base64'));
        written.push(base + '-full.png');
      }
      if (locked) {
        const r = await cdp.send('Runtime.evaluate', { returnByValue: true,
          expression: `(${textCheck.toString()})(${JSON.stringify(locked)})` }, s);
        const results = r.result.value || [];
        fs.writeFileSync(base + '-text.json', JSON.stringify({ url: a.url, width: w, results }, null, 1));
        const bad = results.filter((x) => x.state === 'hidden' || x.state === 'missing');
        console.log(`  ${w}px locked text: ${results.length - bad.length}/${results.length} visible or folded` + (bad.length ? `, ${bad.length} HIDDEN or MISSING` : ''));
      }
      {
        // page facts at this width: how long it is to scroll and how many words are on show
        const r = await cdp.send('Runtime.evaluate', { returnByValue: true, expression: `(${pageFacts.toString()})()` }, s);
        const v = r.result.value;
        fs.writeFileSync(base + '-page.json', JSON.stringify({ url: a.url, width: w, ...v }, null, 1));
        console.log(`  ${w}px page: ${v.screens} screens to scroll, ${v.words_shown} words shown, ${v.words_folded} folded away`);
      }
      if (a.audit && w < 768) {
        const r = await cdp.send('Runtime.evaluate', { returnByValue: true, expression: `(${phoneAudit.toString()})()` }, s);
        const v = r.result.value;
        fs.writeFileSync(base + '-audit.json', JSON.stringify({ url: a.url, width: w, ...v }, null, 1));
        console.log(`  ${w}px phone audit: ${v.tap_targets_under_44px.length} small tap targets, ${v.text_under_16px.length} small text blocks, call to action without scrolling: ${v.cta_without_scrolling ? 'yes (' + v.cta_found + ')' : 'NO'}`);
      }
      await cdp.send('Target.closeTarget', { targetId });
    }
  } finally {
    try { await cdp.send('Browser.close'); } catch { /* already closed */ }
    chrome.proc.kill();
    await sleep(300);
    fs.rmSync(chrome.profile, { recursive: true, force: true }); // our own throwaway profile
  }
  console.log(`Saved ${written.length} screenshots to ${a.out}`);
}

main().catch((e) => { console.error('screens.mjs: ' + e.message); process.exit(1); });
