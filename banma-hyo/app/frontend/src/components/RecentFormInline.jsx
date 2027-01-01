import { officialRecentForm, formatCompactRun, formatRunResult, formatRunClass, INLINE_FORM_COUNT } from '../recentFormDisplay.js'
import RESULTS from '../data/results_from_pdf.json'
import VERIFIED from '../data/verified_results.json'

// 表示専用。近走（直近4走）に「○月○日」と公式タイムを添える。予想計算には使わない。
const byName = {}
function addRun(name, run) {
  if (!name) return
  const list = (byName[name] ||= [])
  const i = list.findIndex(r => r.rid === run.rid)
  if (i >= 0) { if (!list[i].time && run.time) list[i] = { ...list[i], time: run.time }; return }
  list.push(run)
}
for (const [rid, rows] of Object.entries(RESULTS.races || {})) {
  if (!Array.isArray(rows)) continue
  const field = rows.length
  for (const h of rows) addRun(h.name, { rid, date: ridToDate(rid), finish: h.finish ?? null, field, status: h.finish == null ? 'unknown' : 'finished', time: h.time || null })
}
for (const [rid, race] of Object.entries(VERIFIED.races || {})) {
  const rows = race?.finishes || []
  const field = rows.filter(f => !['withdrawn', 'excluded'].includes(f.status)).length || rows.length
  for (const h of rows) addRun(h.name, { rid, date: race.race_date || ridToDate(rid), finish: h.finish ?? null, field, status: h.status || (h.finish == null ? 'unknown' : 'finished'), time: h.time || null })
}
for (const list of Object.values(byName)) list.sort((a, b) => (a.rid < b.rid ? 1 : -1))

function ridToDate(rid) {
  const m = String(rid).match(/^(\d{4})(\d{2})(\d{2})/)
  return m ? `${m[1]}-${m[2]}-${m[3]}` : ''
}
function ridOf(raceId) {
  const m = String(raceId || '').match(/(\d{4})-?(\d{2})-?(\d{2})[-_]?R(\d{1,2})/i)
  return m ? `${m[1]}${m[2]}${m[3]}-R${String(m[4]).padStart(2, '0')}` : String(raceId || '')
}
export function formatMonthDay(date, refDate) {
  if (!date) return ''
  const y = date.slice(0, 4), md = `${Number(date.slice(5, 7))}月${Number(date.slice(8, 10))}日`
  return refDate && String(refDate).slice(0, 4) !== y ? `${y}年${md}` : md
}
export function formatRaceTime(time) {
  const m = String(time || '').match(/^(\d+)\.(\d{2})\.(\d)$/)
  return m ? `${m[1]}分${m[2]}秒${m[3]}` : (time ? String(time) : '')
}
// 結果データ（タイム付き）を優先し、無ければ従来の公式近走データにフォールバック。
export function recentRunsWithTime(name, raceId, n = INLINE_FORM_COUNT) {
  const rid = ridOf(raceId)
  const timed = (byName[name] || []).filter(r => r.rid < rid).slice(0, n)
  if (timed.length) return timed
  return officialRecentForm(name, raceId, n).map(r => ({ ...r, time: null }))
}

export default function RecentFormInline({ name, raceId, raceDate }) {
  const runs = recentRunsWithTime(name, raceId, INLINE_FORM_COUNT)
  if (!runs.length) {
    return <ol className="kinso-inline" data-recent-form-inline="official" aria-label={`${name}の近走`}><li className="kinso-chip is-missing">—</li></ol>
  }
  return (
    <ol className="kinso-inline kinso-inline-dated" data-recent-form-inline="official" data-recent-form-dated="true" aria-label={`${name}の近走4走（日付・着順・タイム）`}>
      {runs.map((run, i) => {
        const time = formatRaceTime(run.time)
        const official = officialRecentForm(name, raceId, 30).find(o => o.rid === run.rid)
        const cls = official ? formatRunClass(official) : ''
        const result = `${formatRunResult(run)}${cls && cls !== '—' ? ' ' + cls : ''}`
        return (
          <li key={run.rid || i} className={'kinso-chip kinso-dated' + (run.status === 'finished' && run.finish === 1 ? ' is-win' : '')}>
            <span className="kinso-date">{formatMonthDay(run.date, raceDate)}</span>
            <span className="kinso-result">{result}</span>
            {time && <span className="kinso-time">{time}</span>}
          </li>
        )
      })}
    </ol>
  )
}
