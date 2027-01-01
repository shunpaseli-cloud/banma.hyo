import { createServer } from 'vite'
const server = await createServer({ root: process.cwd(), optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true }, cacheDir: '.vite-audit-cache', logLevel: 'error' })
try {
  const ls = await server.ssrLoadModule('/src/learnScore.js')
  const g = await server.ssrLoadModule('/probe_glob.js')
  const vals = Object.values(g.mods)
  console.log('glob files', vals.length, 'types', [...new Set(vals.map(v => Array.isArray(v) ? 'array' : typeof v))], 'has races key', vals.map(v => v && v.races ? 1 : 0).join(''))
  const flat = vals.flatMap(d => d.races || d)
  console.log('flat len', flat.length, 'first type', Array.isArray(flat[0]) ? 'array' : typeof flat[0], 'first race_id', flat[0]?.race_id)
} finally { await server.close() }
process.exit(0)
