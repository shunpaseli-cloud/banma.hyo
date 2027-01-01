import { spawn } from 'node:child_process'
const port = 9347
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
const check = (name, cond, extra) => { results.push({ name, ok: !!cond, extra }) }
const BASE = 'https://shunpaseli-cloud.github.io/banma.hyo/'
async function open(url, waitSel = '.results-table tbody, .confidence-rank, article') { await send('Page.navigate', { url }); await sleep(3500); for (let i = 0; i < 30; i++) { if (await ev(`document.querySelectorAll(${JSON.stringify(waitSel)}).length`)) break; await sleep(500) } }
const pageState = () => ev(`(()=>({url:location.href, nav:[...document.querySelectorAll('nav.nav button')].map(b=>b.textContent.trim()), active:[...document.querySelectorAll('nav.nav button.on')].map(b=>b.textContent.trim()), resultsTable:!!document.querySelector('.results-table'), rows:document.querySelectorAll('.results-table tbody').length, heading:document.querySelector('.view-heading h2')?.textContent||null, confidenceRank:!!document.querySelector('.confidence-rank'), confidenceCards:document.querySelectorAll('[data-confidence]').length, recommendationCards:document.querySelectorAll('.recommendation-card').length, racecardTables:document.querySelectorAll('.racecard-table, .race-cards').length, snapshotInfo:!!document.querySelector('.snapshot-info'), date:document.querySelector('input[type=date]')?.value||null, errors:window.__errs||[]}))()`)
const detail = n => ev(`(()=>{const tb=document.querySelectorAll('.results-table tbody')[${n}];return {open:tb.querySelector('details').open, body:!!tb.querySelector('.disclosure-body'), entries:tb.querySelector('.results-entries')?.getAttribute('data-results-entries')||null, moisture:tb.querySelector('.results-moisture')?.textContent||null, boxMarks:[...tb.querySelectorAll('.results-box-marked .results-mark')].map(x=>x.textContent).join(''), entryMarks:[...new Set([...tb.querySelectorAll('.results-entries .mark-in')].map(x=>x.textContent).filter(Boolean))].join(''), dates:[...tb.querySelectorAll('.kinso-date')].slice(0,4).map(x=>x.textContent)}})()`)
const click = (n, sel) => ev(`(()=>{const tb=document.querySelectorAll('.results-table tbody')[${n}];const el=tb.querySelector(${JSON.stringify(sel)});el.click();return !!el})()`)
try {
  await send('Page.enable')
  // 1) クエリ無しのトップ
  await open(BASE)
  let s = await pageState()
  check('no-query: results table shown', s.resultsTable && s.rows === 12, s)
  check('no-query: nav = [予想・結果, 自信度順]', JSON.stringify(s.nav) === JSON.stringify(['予想・結果','自信度順']), s.nav)
  check('no-query: 予想・結果 active', JSON.stringify(s.active) === JSON.stringify(['予想・結果']), s.active)
  check('no-query: SnapshotInfo hidden', s.snapshotInfo === false)
  check('no-query: no recommendation cards / racecard', s.recommendationCards === 0, s)
  let d = await detail(0); check('1R initially closed', !d.open && !d.body, d)
  await click(0, 'tr[data-race-id] td[data-box-numbers]'); await sleep(300)
  d = await detail(0); check('1R tap opens detail', d.open && d.body, d)
  check('1R detail entries/moisture/marks', d.entries && d.moisture && d.moisture.includes('馬場水分') && /◎/.test(d.boxMarks) && d.entryMarks.length > 0, d)
  await click(0, 'tr[data-race-id] td[data-box-numbers]'); await sleep(300)
  d = await detail(0); check('1R tap closes detail', !d.open && !d.body, d)
  await click(8, 'tr[data-race-id] th.results-race-number'); await sleep(300)
  d = await detail(8); check('9R R-number tap opens detail', d.open && d.body && d.entries, d)
  await send('Page.captureScreenshot', { format: 'png' }).then(r => {})
  // 2) 自信度順タブ
  await ev(`[...document.querySelectorAll('nav.nav button')].find(b=>b.textContent.trim()==='自信度順').click()`); await sleep(2500)
  for (let i = 0; i < 20; i++) { if (await ev('!!document.querySelector(".confidence-rank")')) break; await sleep(500) }
  s = await pageState()
  check('自信度順 tab shows confidence view', s.confidenceRank && !s.resultsTable, s)
  check('自信度順 active & nav unchanged', JSON.stringify(s.active) === JSON.stringify(['自信度順']) && JSON.stringify(s.nav) === JSON.stringify(['予想・結果','自信度順']), { active: s.active, nav: s.nav, url: s.url })
  await ev(`[...document.querySelectorAll('nav.nav button')].find(b=>b.textContent.trim()==='予想・結果').click()`); await sleep(2500)
  for (let i = 0; i < 20; i++) { if (await ev('document.querySelectorAll(".results-table tbody").length')) break; await sleep(500) }
  s = await pageState()
  check('back to 予想・結果', s.resultsTable && s.rows === 12 && JSON.stringify(s.active) === JSON.stringify(['予想・結果']), { url: s.url, active: s.active })
  // 3) 旧URL・不正値
  for (const q of ['?view=races&date=2026-12-28', '?view=racecard&date=2026-12-28', '?view=bogus&date=2026-12-28', '?view=confidence-results&date=2026-12-28', '?view=results&date=2026-12-28']) {
    await open(BASE + q)
    s = await pageState()
    check(`${q} -> 予想・結果`, s.resultsTable && s.rows === 12 && JSON.stringify(s.nav) === JSON.stringify(['予想・結果','自信度順']) && JSON.stringify(s.active) === JSON.stringify(['予想・結果']), { rows: s.rows, active: s.active, url: s.url })
  }
  await open(BASE + '?view=confidence&date=2026-12-28', '.confidence-rank')
  s = await pageState()
  check('?view=confidence -> 自信度順', s.confidenceRank && !s.resultsTable && JSON.stringify(s.active) === JSON.stringify(['自信度順']), { active: s.active, cards: s.confidenceCards })
  // 4) 過去日
  for (const dd of ['2026-11-14', '2026-12-12', '2026-12-21']) {
    await open(BASE + '?date=' + dd)
    s = await pageState()
    await click(0, 'tr[data-race-id] td'); await sleep(300)
    d = await detail(0)
    check(`${dd} default results opens detail`, s.resultsTable && s.rows === 12 && d.open && d.body, { rows: s.rows, entries: d.entries, moisture: d.moisture })
  }
} catch (e) { results.push({ name: 'exception', ok: false, extra: String(e) }) }
console.log(new Date().toString())
console.log(JSON.stringify(results, null, 1))
console.log(results.every(r => r.ok) ? 'ALL_OK' : 'SOME_FAIL')
ws.close(); chrome.kill()
process.exit(0)
