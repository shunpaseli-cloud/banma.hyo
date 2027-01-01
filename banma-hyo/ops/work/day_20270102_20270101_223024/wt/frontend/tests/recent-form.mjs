import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { mkdtemp, writeFile, rm } from 'node:fs/promises'
import { execFileSync } from 'node:child_process'

const MODEL = 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893'
const sha = buf => createHash('sha256').update(buf).digest('hex')
const memory = new Map()
globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }

const server = await createServer({ server: { middlewareMode: true }, logLevel: 'error' })
try {
  const {
    officialRecentForm, formatRun, formatRunResult, formatRunClass, formatCompactRun,
    normalizeRaceId, OFFICIAL_FORM_META, INLINE_FORM_COUNT,
  } = await server.ssrLoadModule('/src/recentFormDisplay.js')
  const { default: RecentForm } = await server.ssrLoadModule('/src/components/RecentForm.jsx')
  const { default: RecentFormBody } = await server.ssrLoadModule('/src/components/RecentFormBody.jsx')
  const { default: RecentFormInline } = await server.ssrLoadModule('/src/components/RecentFormInline.jsx')
  const { default: RaceCardsView } = await server.ssrLoadModule('/src/components/RaceCardsView.jsx')
  const { default: RaceCard } = await server.ssrLoadModule('/src/components/RaceCard.jsx')
  const { racecardDay } = await server.ssrLoadModule('/src/racecardData.js')
  const { RACECARD_DATES } = await server.ssrLoadModule('/src/racecards.js')
  const { dayInfo } = await server.ssrLoadModule('/src/lib/paginate.js')

  assert.equal(sha(await readFile('src/data/learned_model.json')), MODEL, 'learned_model.json must stay unchanged')
  assert.equal(OFFICIAL_FORM_META.purpose.includes('display-only'), true)
  assert.equal(OFFICIAL_FORM_META.date_last, '2026-11-28')
  assert.equal(normalizeRaceId('2026-11-28-R1'), '20261128-R01')
  assert.equal(INLINE_FORM_COUNT, 4)

  const before = JSON.stringify(officialRecentForm('サクセスドリーム', '20261128-R01', 4))
  const runs = officialRecentForm('サクセスドリーム', '20261128-R01')
  assert.equal(JSON.stringify(officialRecentForm('サクセスドリーム', '20261128-R01')), before, 'lookup must not mutate the catalog')
  assert.equal(runs.length, 4)
  assert.equal(runs[0].date, '2026-11-16')
  assert.equal(runs[0].class, 'C2-4')
  assert.equal(formatRunResult(runs[0]), '5着/10')
  assert.equal(formatCompactRun(runs[0]), '5着/10 C2-4')
  assert.ok(runs.every(r => r.rid < '20261128-R01'))

  const nov28win = officialRecentForm('サクセスドリーム', '20261129-R01').find(r => r.rid === '20261128-R01')
  assert.ok(nov28win, '11/28 official result must be in the catalog for later cards')
  assert.equal(nov28win.finish, 1)
  assert.equal(nov28win.class, 'C2-4')
  assert.equal(nov28win.field, 10)
  assert.equal(formatCompactRun(nov28win), '1着/10 C2-4')

  const dq = officialRecentForm('ホリセンダイヤ', '20261129-R01').find(r => r.rid === '20261128-R01')
  assert.ok(dq)
  assert.equal(dq.status, 'disqualified')
  assert.equal(formatRunResult(dq), '失格/10')
  assert.equal(formatCompactRun(dq), '失格/10 C2-4')

  const maker = officialRecentForm('ジェイメーカー', '20261128-R01', 8)
  const dnf = maker.find(r => r.date === '2026-08-16')
  assert.ok(dnf, '8/16 official run must be present')
  assert.equal(dnf.status, 'dnf')
  assert.equal(dnf.class, 'C2-6')
  assert.ok(formatRunResult(dnf).startsWith('中止'))
  assert.equal(dnf.finish, null)

  const scratch = officialRecentForm('シンエイライデン', '20261128-R01', 5).find(r => r.date === '2026-11-23')
  assert.ok(scratch)
  assert.equal(scratch.status, 'withdrawn')
  assert.equal(formatRunResult(scratch), '取消')
  assert.equal(formatCompactRun(scratch).startsWith('取消'), true)
  assert.equal(formatRunClass({ class: null }), '—')
  assert.equal(formatRunResult({ status: 'finished', finish: null, field: 10 }), '—')
  assert.equal(formatCompactRun({ status: 'finished', finish: 3, field: 10, class: 'B3-7' }), '3着/10 B3-7')
  assert.deepEqual(officialRecentForm('存在しない馬名xyz', '20261128-R01', 4), [])

  const card = racecardDay('2026-11-28')
  const race = card.races[0]
  const box = [9, 10, 8]
  const body = renderToStaticMarkup(createElement(RecentFormBody, { raceId: race.race_id, raceDate: race.race_date, entries: race.entries, boxUmaban: box }))
  const open = renderToStaticMarkup(createElement(RecentForm, { raceId: race.race_id, raceDate: race.race_date, entries: race.entries, boxUmaban: box, initiallyOpen: true }))
  assert.ok(body.includes('kinso-panel') && body.includes('#16130F') === false)
  assert.ok(body.includes('9番 サクセスドリーム') && body.includes('BOX'))
  assert.ok(body.includes('11/16') && body.includes('C2-4') && body.includes('5着/10'))
  assert.ok(body.includes('中止'), 'DNF must display 中止, not a guessed position')
  assert.ok(!body.includes('overflow-x:auto'))
  assert.ok(open.includes('近走の詳細（公式）'))
  for (const e of race.entries) assert.ok(body.includes(e.name))

  const racecardHtml = renderToStaticMarkup(createElement(RaceCardsView, { date: '2026-11-28', onDate: () => {} }))
  assert.equal((racecardHtml.match(/近走の詳細（公式）/g) || []).length, 12)
  assert.ok(racecardHtml.includes('data-recent-form-inline="official"'))
  for (const e of card.races.flatMap(r => r.entries)) {
    assert.ok(racecardHtml.includes(`aria-label="${e.name}の近走`) || racecardHtml.includes(`aria-label="${e.name}の近走4走"`), `racecard missing inline form for ${e.name}`)
  }
  assert.ok(racecardHtml.includes('5着/10 C2-4'), 'inline chip format class+finish')

  const predRace = dayInfo('2026-11-28').races[0]
  const pred = renderToStaticMarkup(createElement(RaceCard, { race: predRace }))
  assert.ok(pred.includes('近走の詳細（公式）'))
  assert.ok(pred.includes('data-recent-form-inline="official"'))
  assert.ok(pred.includes('3頭BOX') || pred.includes('軸') || pred.includes('推奨') || pred.includes('見送り'))
  for (const e of predRace.entries) {
    assert.ok(pred.includes(e.name), `prediction card missing ${e.name}`)
    assert.ok(pred.includes(`aria-label="${e.name}の近走`) || pred.includes(`aria-label="${e.name}の近走4走"`), `prediction card missing inline form for ${e.name}`)
  }
  const inline = renderToStaticMarkup(createElement(RecentFormInline, { name: 'サクセスドリーム', raceId: '20261128-R01', raceDate: '2026-11-28' }))
  assert.ok(inline.includes('5着/10 C2-4'))
  assert.equal((inline.match(/kinso-chip/g) || []).length, 4)

  for (const date of ['2026-11-29', '2026-11-30']) {
    if (!RACECARD_DATES.includes(date)) continue
    const day = racecardDay(date)
    const html = renderToStaticMarkup(createElement(RaceCardsView, { date, onDate: () => {} }))
    for (const e of day.races.flatMap(r => r.entries)) {
      assert.ok(html.includes(`aria-label="${e.name}の近走`) || html.includes(`aria-label="${e.name}の近走4走"`), `${date} missing inline form for ${e.name}`)
    }
    const info = dayInfo(date)
    if (info?.races?.[0]) {
      const cardHtml = renderToStaticMarkup(createElement(RaceCard, { race: info.races[0] }))
      assert.ok(cardHtml.includes('data-recent-form-inline="official"'), `${date} prediction card must show inline 近走`)
    }
  }

  const css = await readFile(new URL('../src/styles/theme.css', import.meta.url), 'utf8')
  for (const token of ['#16130F', '#F3EEE4', '#D85A2A', '#221E18', '.kinso-panel', '.kinso-inline', '.kinso-chip', 'flex-wrap', 'overflow-wrap:anywhere']) {
    assert.ok(css.includes(token), `theme must include ${token}`)
  }
  const kinso = css.slice(css.indexOf('/* Display-only official recent form'))
  assert.ok(!/overflow(?:-x)?\s*:\s*(?:auto|scroll)/.test(kinso), '近走 CSS must not introduce horizontal scroll')
  assert.ok(!/min-width\s*:\s*\d{3,}px/.test(kinso))

  if (process.env.BANMA_HEADLESS === '1') {
    const temp = await mkdtemp(path.join(tmpdir(), 'banma-kinso-'))
    try {
      const escape = s => s.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
      const sample = `<div class="app"><div class="card"><div class="participants-scroll"><table class="horses"><thead><tr><th>馬番・馬名</th><th>騎手</th><th>斤量</th></tr></thead><tbody><tr><td><div class="horse-id-line">9番 サクセスドリーム</div>${inline}</td><td>中村太陽</td><td>620kg</td></tr></tbody></table></div><div class="rc-list"><table class="rc-horses"><colgroup><col class="rc-col-num" /><col /><col class="rc-col-wt" /><col class="rc-col-jk" /></colgroup><tbody><tr><td><span class="rc-gate g8">8</span><b>9</b></td><td><span class="rc-name">サクセスドリーム</span><small>牝3</small>${inline}</td><td>620</td><td>中村太陽</td></tr></tbody></table>${body}</div></div></div>`
      let frames = ''
      for (const width of [320, 375, 880]) {
        const inner = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${css}</style><main class="app" style="max-width:${width}px">${sample}</main>`
        frames += `<iframe data-width="${width}" style="width:${width}px;height:2400px;border:0" srcdoc="${escape(inner)}"></iframe>`
      }
      const measure = `window.addEventListener('load',()=>{
        const reports=[...document.querySelectorAll('iframe')].map(frame=>{
          const doc=frame.contentDocument, win=frame.contentWindow;
          const els=[...doc.querySelectorAll('.kinso-panel,.kinso-horse,.kinso-runs,.kinso-run,.kinso-horse-head,.kinso-inline,.kinso-chip,.participants-scroll,.horses,.rc-horses,.app')];
          return {width:win.innerWidth, noOverflow:els.every(el=>el.scrollWidth<=el.clientWidth+1 && el.getBoundingClientRect().right<=win.innerWidth+1),
            bg:win.getComputedStyle(doc.querySelector('.kinso-chip')).backgroundColor};
        });
        const report=document.createElement('pre');report.id='measurements';report.textContent=JSON.stringify(reports);document.body.appendChild(report);
      });`
      const file = path.join(temp, 'render.html')
      await writeFile(file, `<!doctype html><meta charset="utf-8">${frames}<script>${measure}</script>`)
      const output = execFileSync('/usr/bin/google-chrome', ['--headless', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--disable-background-networking', `--user-data-dir=${path.join(temp, 'profile')}`, '--no-first-run', '--no-default-browser-check', '--virtual-time-budget=5000', '--dump-dom', `file://${file}`], { encoding: 'utf8', timeout: 90000, maxBuffer: 20 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe'] })
      const match = output.match(/<pre id="measurements">([\s\S]*?)<\/pre>/)
      assert.ok(match, 'headless renderer must report measurements')
      const reports = JSON.parse(match[1])
      for (const r of reports) {
        assert.ok(r.noOverflow, `${r.width}px: 近走 must not overflow horizontally`)
        assert.ok(r.bg.includes('22, 19, 15') || r.bg.includes('#16130F'), 'night-dirt background')
      }
      console.log('PASS headless 320/375/880 no horizontal overflow', JSON.stringify(reports))
    } finally {
      await rm(temp, { recursive: true, force: true }).catch(() => {})
    }
  }

  console.log('PASS recent-form display: official last-4 inline 着/頭 クラス, 詳細開閉, 取消/中止/失格, missing as —, 11/28 official results, no model change, night-dirt CSS, no kinso horizontal scroll rules.')
} finally {
  await server.close()
}
