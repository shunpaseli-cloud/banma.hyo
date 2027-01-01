// 6,979R 検算: 実装した JS 関数（gateMetrics / gatePasses）をそのまま呼ぶ。検算用に適用開始日を 2023-01-01 に上書き。
import fs from 'fs'
import { createServer } from 'vite'
const server = await createServer({ optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true }, logLevel: 'error' })
const G = await server.ssrLoadModule('/src/age3TwoConditionGate.js')
const rows = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))
const cfg = { ...G.AGE3_TWO_CONDITION_GATE, effective_from_race_date: '2023-01-01' }
let maxd = 0
const res = rows.map(r => {
  const m = G.gateMetrics(r.scores)
  maxd = Math.max(maxd, Math.abs(m.sd - r.ref_sd), Math.abs(m.gap12_sd - r.ref_gap), Math.abs(m.top3_mass - r.ref_mass))
  const pass = G.gatePasses(m, cfg)
  const applies = r.date >= cfg.effective_from_race_date && r.layer === '≤3歳'
  const keep = !applies || pass
  // default config: production effective date
  const appliesDefault = r.date >= G.AGE3_TWO_CONDITION_GATE.effective_from_race_date && r.layer === '≤3歳'
  return { ...r, keep, keepDefault: !appliesDefault, pass }
})
function agg(f, k) { const s = res.filter(x => f(x) && x[k]); const n = s.length; const h = s.reduce((a, x) => a + x.hit, 0); const p = s.reduce((a, x) => a + x.pay, 0); return { n, hits: h, hit_pct: +(h / n * 100).toFixed(2), roi_pct: +(p / (n * 600) * 100).toFixed(2) } }
const periods = { '2026年テスト': x => x.test, '確認期間 2025-01-01〜2026-11-07': x => x.check, '通算': x => true }
console.log('effective_from default =', G.AGE3_TWO_CONDITION_GATE.effective_from_race_date, ' thresholds', G.AGE3_TWO_CONDITION_GATE.top3_mass_gt, G.AGE3_TWO_CONDITION_GATE.gap12_sd_lt)
console.log('max abs diff vs build_dataset2 reference (sd/gap12_sd/top3_mass):', maxd)
for (const [nm, f] of Object.entries(periods)) console.log(nm, 'baseline', JSON.stringify(agg(f, 'rid')), 'gate(検証用 2023-01-01〜)', JSON.stringify(agg(f, 'keep')), 'default本番設定', JSON.stringify(agg(f, 'keepDefault')))
// polarity sanity
console.log('polarity:', G.gatePasses({ top3_mass: 0.6584, gap12_sd: 1.0447 }), G.gatePasses({ top3_mass: 0.6583, gap12_sd: 0.5 }), G.gatePasses({ top3_mass: 0.7, gap12_sd: 1.0448 }))
await server.close()
