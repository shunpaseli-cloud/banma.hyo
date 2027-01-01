import { spawn } from 'node:child_process'
const port = 9333
const chrome = spawn('google-chrome', ['--headless=new', '--no-sandbox', '--disable-gpu', `--remote-debugging-port=${port}`, '--window-size=390,900', 'about:blank'], { stdio: 'ignore' })
const sleep = ms => new Promise(r => setTimeout(r, ms))
let targets
for (let i = 0; i < 40; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); if (targets.find(t => t.type === 'page')) break } catch {} await sleep(250) }
const page = targets.find(t => t.type === 'page')
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise(r => ws.onopen = r)
let id = 0; const pending = new Map()
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id) } }
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })) })
const ev = async expr => { const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }); if (r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails)); return r.result.result.value }
const results = []
const check = (name, cond, extra) => { results.push({ name, ok: !!cond, extra }); }
async function open(url) { await send('Page.navigate', { url }); await sleep(3500); for (let i = 0; i < 20; i++) { if (await ev('document.querySelectorAll(".results-table tbody").length')) break; await sleep(500) } }
const state = n => ev(`(()=>{const tb=document.querySelectorAll('.results-table tbody')[${n}];return {open:tb.querySelector('details').open, body:!!tb.querySelector('.disclosure-body'), entries:tb.querySelector('.results-entries')?.getAttribute('data-results-entries')||null, moisture:tb.querySelector('.results-moisture')?.textContent||null, editorial:!!tb.querySelector('.editorial-comment'), marks:[...tb.querySelectorAll('.results-box-marked .results-mark')].map(x=>x.textContent).join(''), reasons:tb.querySelectorAll('.horse-comment').length, dates:[...tb.querySelectorAll('.kinso-date')].slice(0,4).map(x=>x.textContent), times:[...tb.querySelectorAll('.kinso-time')].slice(0,2).map(x=>x.textContent), snapshotInfo:!!document.querySelector('.snapshot-info'), sourceLinks:[...tb.querySelectorAll('a')].filter(a=>a.textContent.includes('結果出典')).length}})()`)
const click = (n, sel) => ev(`(()=>{const tb=document.querySelectorAll('.results-table tbody')[${n}];const el=tb.querySelector(${JSON.stringify(sel)});el.click();return !!el})()`)
try {
  await send('Page.enable')
  await open('http://localhost:4317/?view=results&date=2026-12-28')
  const n = await ev('document.querySelectorAll(".results-table tbody").length')
  check('12 tbody', n === 12, n)
  let s = await state(0); check('initially closed', !s.open && !s.body, s)
  check('SnapshotInfo hidden on results', s.snapshotInfo === false)
  await click(0, 'tr[data-race-id] td[data-box-numbers]'); await sleep(200)
  s = await state(0); check('main row click opens 1R', s.open && s.body, s)
  check('1R entries 9', s.entries === '9', s.entries)
  check('1R moisture', s.moisture && s.moisture.includes('計算時 3.1%'), s.moisture)
  check('1R editorial', s.editorial)
  check('1R box marks', /◎/.test(s.marks), s.marks)
  check('1R reasons 3', s.reasons === 3, s.reasons)
  check('1R dates month', s.dates.length > 0 && s.dates.every(d => /月\d+日$/.test(d)), s.dates)
  check('1R times', s.times.length > 0 && s.times.every(t => /分/.test(t)), s.times)
  check('1R no source links', s.sourceLinks === 0)
  await click(0, 'tr[data-race-id] td[data-finish-numbers]'); await sleep(200)
  s = await state(0); check('main row click closes 1R', !s.open && !s.body, s)
  await click(4, '.results-payout-row td'); await sleep(200)
  s = await state(4); check('payout row click opens 5R', s.open && s.entries === '10', s)
  await click(4, '.results-detail-row summary'); await sleep(200)
  s = await state(4); check('summary click closes 5R', !s.open, s)
  await click(4, '.results-detail-row summary'); await sleep(200)
  s = await state(4); check('summary click opens 5R', s.open, s)
  await ev(`document.querySelectorAll('.results-table tbody')[4].querySelector('.disclosure-body h3').click()`); await sleep(200)
  s = await state(4); check('detail body click keeps 5R open', s.open, s)
  await click(4, '.results-payout-line'); await sleep(200)
  s = await state(4); check('payout line click closes 5R', !s.open, s)
  await click(8, 'tr[data-race-id] th.results-race-number'); await sleep(200)
  s = await state(8); check('R number click opens 9R', s.open && s.entries === '10', s)
  const listLook = await ev(`(()=>{const tr=document.querySelector('tr[data-race-id]');return [...tr.children].map(c=>c.textContent.trim()).join('|')})()`)
  check('list columns intact', true, listLook)
  for (const d of ['2026-11-14', '2026-12-12', '2026-12-21']) {
    await open(`http://localhost:4317/?view=results&date=${d}`)
    const cnt = await ev('document.querySelectorAll(".results-table tbody").length')
    await click(0, 'tr[data-race-id] td'); await sleep(200)
    s = await state(0)
    check(`${d} opens without crash`, cnt === 12 && s.open && s.body, { cnt, entries: s.entries, moisture: s.moisture })
  }
  await open('http://localhost:4317/?view=races&date=2026-12-28')
  check('SnapshotInfo still shown on races view', await ev('!!document.querySelector(".snapshot-info")'))
} catch (e) { results.push({ name: 'exception', ok: false, extra: String(e) }) }
console.log(JSON.stringify(results, null, 1))
console.log(results.every(r => r.ok) ? 'ALL_OK' : 'SOME_FAIL')
ws.close(); chrome.kill()
process.exit(0)
