import { DATA, validPdfRaces } from '../dataSource.js'
import { pickUpcoming, todayJST } from '../upcoming.js'
import SNAPSHOT from '../data/prediction_snapshot.json'
// 日付別レース索引: 同梱PDF(当日) + src/data/past/*.json（公式PDFから取得済みの開催）
const PAST = import.meta.glob('../data/past/*.json', { eager: true, import: 'default' })
const BY_DATE = {}
function add(races, verified) {
  for (const r of races || []) {
    if (!r.race_date) continue
    const d = (BY_DATE[r.race_date] ||= { races: [], verified: true, ids: new Set() })
    if (d.ids.has(r.race_id)) continue
    d.ids.add(r.race_id); d.races.push(r); d.verified = d.verified && verified
  }
}
add(DATA.races, !DATA.warning)
for (const races of Object.values(PAST)) { try { add(races, validPdfRaces({ source: 'pdf' }, races)) } catch (e) { console.error('[past]', e) } }
for (const d of Object.values(BY_DATE)) d.races.sort((a, b) => a.race_no - b.race_no)
export const DATES = Object.keys(BY_DATE).sort()
export const UPCOMING = pickUpcoming(DATA.races)
// 公開予想（同梱 prediction_snapshot.json）の日付。出走表データ(races_from_pdf/past)に未収録の開催日でも公開予想があれば選べる。
export const SNAPSHOT_DATES = [...new Set((SNAPSHOT.races || []).map(r => r.race_date).filter(Boolean))].sort()
// 初期表示: 今日以降で最も近い「出走表または公開予想のある日」。無ければ最新の公開予想日。
export function pickDefaultDate({ dates = [], snapshotDates = [], today = todayJST(), upcoming = null } = {}) {
  const all = [...new Set([...dates, ...snapshotDates])].sort()
  return all.find(d => d >= today) || snapshotDates[snapshotDates.length - 1] || upcoming || all[all.length - 1] || today
}
export const DEFAULT_DATE = pickDefaultDate({ dates: DATES, snapshotDates: SNAPSHOT_DATES, upcoming: UPCOMING.date })
export function dayInfo(date) { const d = BY_DATE[date]; return d ? { races: d.races, verified: d.verified } : { races: [], verified: false } }
export function listRaces({ limit = 2, offset = 0, date = DEFAULT_DATE } = {}) {
  const R = dayInfo(date).races, items = R.slice(offset, offset + limit)
  return { items, total: R.length, has_more: offset + items.length < R.length }
}
