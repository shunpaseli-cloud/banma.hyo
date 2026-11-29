import { officialRecentForm, formatCompactRun, INLINE_FORM_COUNT } from '../recentFormDisplay.js'

export default function RecentFormInline({ name, raceId, raceDate }) {
  const runs = officialRecentForm(name, raceId, INLINE_FORM_COUNT)
  if (!runs.length) {
    return <ol className="kinso-inline" data-recent-form-inline="official" aria-label={`${name}の近走`}><li className="kinso-chip is-missing">—</li></ol>
  }
  return (
    <ol className="kinso-inline" data-recent-form-inline="official" aria-label={`${name}の近走4走`}>
      {runs.map((run, i) => (
        <li key={run.rid || i} className={'kinso-chip' + (run.status === 'finished' && run.finish === 1 ? ' is-win' : '')}>
          {formatCompactRun(run)}
        </li>
      ))}
    </ol>
  )
}
