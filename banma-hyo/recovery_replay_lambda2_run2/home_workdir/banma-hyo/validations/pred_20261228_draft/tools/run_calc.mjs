// Draft-only runner: loads production calculateRows via vite SSR, never writes into the repo.



const [,, root, racesFile, weatherFile, v2log, outFile] = process.argv
const server = await createServer({ root, optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true } })
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
try {
  const { calculateRows } = await server.ssrLoadModule('/src/calculateSnapshot.js')
  const races = JSON.parse(await fs.readFile(racesFile, 'utf8'))
  const raw = JSON.parse(await fs.readFile(weatherFile, 'utf8'))
  const generated = new Date().toLocaleString('sv-SE', { timeZone: 'Asia/Tokyo' }).replace(' ', 'T') + '+09:00'
  let rows
  if (v2log && v2log !== '-') {
    const log = JSON.parse(await fs.readFile(v2log, 'utf8'))
    const { effectiveV2Map } = await server.ssrLoadModule('/src/moistureV2.js')
    const m = effectiveV2Map(log, new Set(races.map(r => r.race_id)))
    rows = calculateRows(races, raw, generated, { moistureV2: m })
  } else rows = calculateRows(races, raw, generated)
  await fs.writeFile(outFile, JSON.stringify({ generated, rows }, null, 1))
  console.log('rows', rows.length, 'generated', generated)
} finally { await server.close() }
