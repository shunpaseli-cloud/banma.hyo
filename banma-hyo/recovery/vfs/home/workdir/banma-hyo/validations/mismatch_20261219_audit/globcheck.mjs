import fs from 'node:fs/promises'
const ROOT='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
const {createServer}=await import(ROOT+'/node_modules/vite/dist/node/index.js')
const server=await createServer({root:ROOT,logLevel:'error',optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true}})
try{
 const m=await server.ssrLoadModule('/src/learnScore.js')
 console.log(Object.keys(m))
 const g=await server.ssrLoadModule('/src/__globcheck.js').catch(e=>null)
} finally { await server.close() }
