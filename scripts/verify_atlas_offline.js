/**
 * Verify that the atlas red-point layer renders while satellite tiles are unreachable.
 *
 * This reproduces the server-side failure mode: Esri tile requests are held pending
 * (not failed fast), so MapLibre's map "load" event never fires. The atlas must still
 * mount boundaries and settlements from the style "load" event.
 *
 * Usage:
 *   node scripts/verify_atlas_offline.js [--base http://127.0.0.1:5180] [--shot <png>] [--out <json>]
 */
const {spawn} = require('child_process');
const fs = require('fs');
const path = require('path');

const args = process.argv.slice(2);
const arg = (name, fallback) => {
  const i = args.indexOf(name);
  return i >= 0 && args[i + 1] ? args[i + 1] : fallback;
};
const ROOT = path.resolve(__dirname, '..');
const EDGE = process.env.EDGE_PATH || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = arg('--base', 'http://127.0.0.1:5180');
const OUT = arg('--out', path.join(ROOT, 'docs', 'red-dot-offline-verification.json'));
const SHOT = arg('--shot', path.join(ROOT, 'docs', 'ui-review', '20-red-dot-offline-fixed.png'));
const PORT = 9230;
const PROFILE = path.join(ROOT, '.runtime', 'verify-edge-profile');
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function json(pathname) {
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}${pathname}`);
      if (r.ok) return await r.json();
    } catch {}
    await sleep(250);
  }
  throw new Error('Edge CDP did not start');
}

class CDP {
  constructor(ws) {
    this.ws = ws; this.id = 0; this.pending = new Map(); this.handlers = [];
    ws.addEventListener('message', ev => {
      const m = JSON.parse(ev.data);
      if (m.id && this.pending.has(m.id)) {
        const {resolve, reject} = this.pending.get(m.id);
        this.pending.delete(m.id);
        m.error ? reject(new Error(JSON.stringify(m.error))) : resolve(m.result);
      } else this.handlers.forEach(h => h(m));
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({id, method, params}));
    return new Promise((resolve, reject) => this.pending.set(id, {resolve, reject}));
  }
  once(method, timeout = 20000) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('timeout ' + method)), timeout);
      const handler = m => {
        if (m.method === method) {
          clearTimeout(timer);
          const i = this.handlers.indexOf(handler);
          if (i >= 0) this.handlers.splice(i, 1);
          resolve(m.params);
        }
      };
      this.handlers.push(handler);
    });
  }
}

(async () => {
  fs.rmSync(PROFILE, {recursive: true, force: true});
  const edge = spawn(EDGE, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--disable-extensions', `--remote-debugging-port=${PORT}`, `--user-data-dir=${PROFILE}`, 'about:blank'], {stdio: 'ignore'});
  let paused = 0;
  try {
    const list = await json('/json/list');
    const page = list.find(t => t.type === 'page') || list[0];
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((res, rej) => { ws.addEventListener('open', res); ws.addEventListener('error', rej); });
    const cdp = new CDP(ws);
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Fetch.enable', {patterns: [{urlPattern: '*arcgisonline.com*', requestStage: 'Request'}]});
    cdp.handlers.push(m => {
      if (m.method !== 'Fetch.requestPaused') return;
      if (m.params.request.url.includes('arcgisonline.com')) { paused++; return; }
      cdp.send('Fetch.continueRequest', {requestId: m.params.requestId}).catch(() => {});
    });
    await cdp.send('Emulation.setDeviceMetricsOverride', {width: 1440, height: 900, deviceScaleFactor: 1, mobile: false});
    const loaded = cdp.once('Page.loadEventFired').catch(() => {});
    await cdp.send('Page.navigate', {url: BASE + '/'});
    await loaded;
    await sleep(9000);
    const measured = await cdp.send('Runtime.evaluate', {
      expression: `(() => ({legend: document.querySelector('.case-legend')?.innerText || '', status: document.querySelector('.atlas-status')?.innerText || '', canvas: document.querySelectorAll('canvas').length}))()`,
      returnByValue: true
    });
    const value = measured.result.value;
    const report = {
      base: BASE,
      mode: 'Esri tile requests held pending; MapLibre load event cannot complete',
      paused_tile_requests: paused,
      legend: value.legend,
      status: value.status,
      canvas_count: value.canvas,
      checks: {
        report_date_and_counts_visible: /\d{4}-\d{2}-\d{2} · \d+ (个国家\/地区|个省级地区)/.test(value.legend),
        no_loading_placeholder: !value.legend.includes('加载中'),
        map_not_stuck_on_loading: !value.status.includes('正在加载地理影像'),
        canvas_present: value.canvas > 0
      }
    };
    report.passed = Object.values(report.checks).every(Boolean);
    fs.mkdirSync(path.dirname(OUT), {recursive: true});
    fs.mkdirSync(path.dirname(SHOT), {recursive: true});
    const shot = await cdp.send('Page.captureScreenshot', {format: 'png'});
    fs.writeFileSync(SHOT, Buffer.from(shot.data, 'base64'));
    fs.writeFileSync(OUT, JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
    if (!report.passed) process.exitCode = 2;
  } finally {
    try { edge.kill(); } catch {}
    await sleep(300);
    try { fs.rmSync(PROFILE, {recursive: true, force: true}); } catch {}
  }
})().catch(e => { console.error('FATAL', e); process.exit(1); });
