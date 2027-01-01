import { lazy, Suspense, useEffect, useState } from 'react'
import SnapshotInfo from './components/SnapshotInfo.jsx'
import DatePicker from './components/DatePicker.jsx'
import { DEFAULT_DATE } from './lib/paginate.js'
const ConfidenceRank=lazy(()=>import('./components/ConfidenceRank.jsx'))
const ConfidenceResults=lazy(()=>import('./components/ConfidenceResults.jsx'))
import { POSTHOC_DATES } from './resultDates.js'

// ナビは「予想・結果」(results) と「自信度順」(confidence) の2つだけ。旧 view=races / view=racecard は results へフォールバック。
export const VIEWS = new Set(['results', 'confidence'])

export function canonicalResultsUrl(href){
 const url=new URL(href);if(url.searchParams.get('view')!=='confidence-results')return null
 url.searchParams.set('view','results');return url.href
}

export function viewSearch(date,view) {
  const query=new URLSearchParams({date})
  if(view&&view!=='results')query.set('view',view)
  return `?${query.toString()}`
}

export default function App() {
  const [view, setView] = useState(() => {
    const v = new URLSearchParams(location.search).get('view') || 'results'
    return v==='confidence-results'?'results':VIEWS.has(v) ? v : 'results'
  })
  const [date, setDate] = useState(() => new URLSearchParams(location.search).get('date') || DEFAULT_DATE)
  useEffect(()=>{const next=canonicalResultsUrl(location.href);if(next)history.replaceState(null,'',next)},[])
  const url = (d, v) => {
    history.replaceState(null, '', viewSearch(d,v))
  }
  const pick = d => { setDate(d); url(d, view) }
  const go = v => { setView(v); url(date, v) }
  return (
    <div className={`app${view==='results'?' app-results':''}`}>
      <header className="masthead">
        <h1>ばん馬表</h1>
        <p>ばんえい競馬 出走表・推奨・公式結果</p>
        <DatePicker date={date} onChange={pick} extra={view==='results'?POSTHOC_DATES:[]} />
        <nav className="nav">
          <button className={view === 'results' ? 'on' : ''} onClick={() => go('results')}>予想・結果</button>
          <button className={view === 'confidence' ? 'on' : ''} onClick={() => go('confidence')}>自信度順</button>
        </nav>
        <p className="auto-note">推奨馬・買い目・公式結果を、日付ごとに確認できます。</p>
      </header>
      <SnapshotInfo date={date} view={view}/>
      <main>

        <Suspense fallback={<p className="loading" role="status">表示を読み込んでいます…</p>}>
        {view === 'confidence' ? (
          <ConfidenceRank date={date} />
        ) : (
          <ConfidenceResults date={date} />
        )}
        </Suspense>
      </main>
      <footer className="foot">予想は参考情報です。未確定の結果は、確定後に照合します。</footer>
    </div>
  )
}
