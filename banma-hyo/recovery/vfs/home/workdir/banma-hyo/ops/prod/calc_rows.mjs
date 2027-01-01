// 本番 calculateRows（src/calculateSnapshot.js）を vite SSR で読み込み、与えた出走表・気象・v2水分で予想行を作る。
// validations/prev_weight_prod_deploy_20261228/run_calc.mjs（12月28日の本番再生成に使ったもの）と同じ呼び方。書き込みは outFile と auditFile のみ。


const [,, root, racesFile, weatherFile, v2mapFile, outFile, auditFile, generatedArg] = process.argv
const server = await createServer({ root, logLevel: 'error', optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true } })
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
try {
  globalThis.__FEATURE_AUDIT__ = []
  const { calculateRows } = await server.ssrLoadModule('/src/calculateSnapshot.js')
  const races = JSON.parse(await fs.readFile(racesFile, 'utf8'))
  const raw = JSON.parse(await fs.readFile(weatherFile, 'utf8'))
  const generated = generatedArg && generatedArg !== '-' ? generatedArg : new Date().toLocaleString('sv-SE', { timeZone: 'Asia/Tokyo' }).replace(' ', 'T') + '+09:00'
  const opts = {}
  if (v2mapFile && v2mapFile !== '-') opts.moistureV2 = JSON.parse(await fs.readFile(v2mapFile, 'utf8'))
  const rows = calculateRows(races, raw, generated, opts)
  await fs.writeFile(outFile, JSON.stringify({ generated, rows }, null, 1))
  await fs.writeFile(auditFile, JSON.stringify(globalThis.__FEATURE_AUDIT__, null, 1))
  console.log(JSON.stringify({ rows: rows.length, generated }))
} finally { await server.close() }
