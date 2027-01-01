import { createServer } from 'vite'
const server = await createServer({ root: process.cwd(), optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true } })
try {
  const m = await server.ssrLoadModule('/probe_glob.js')
  console.log(Object.keys(m.mods).length, Object.keys(m.mods).slice(0,3))
} finally { await server.close() }
