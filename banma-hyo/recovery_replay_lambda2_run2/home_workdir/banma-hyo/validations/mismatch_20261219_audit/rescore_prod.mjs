import fs from 'node:fs/promises'
const ROOT='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
const {createServer}=await import(ROOT+'/node_modules/vite/dist/node/index.js')
const server=await createServer({root:ROOT,logLevel:'error',optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true}})
const P=JSON.parse(await fs.readFile('prod_features_1219.json'))
const P9=JSON.parse(await fs.readFile(ROOT+'/src/data/learned_model_y_signals_p9.json'))
const RAIN=JSON.parse(await fs.readFile(ROOT+'/src/data/learned_model_rain.json'))
try{
 const LC=await server.ssrLoadModule('/src/learnCore.js')
 const res={}
 for(const [rid,v] of Object.entries(P)){
  const arr=v.horses.map(h=>{const x29=h.x29.map(z=>z==null?NaN:z); const ex=h.extras.map(z=>z==null?NaN:z); return {u:h.u,x:[...x29,...ex], rain29:LC.applyModel(RAIN.final.finish,x29), y:LC.applyModel(P9.rain_final.finish,[...x29,...ex]), stored:h.raw}})
  res[rid]=arr
  console.log(rid, v.method, arr.map(a=>`${a.u}:${a.stored}/${a.y.toFixed(4)}/${a.rain29.toFixed(4)}`).join(' '))
 }
 await fs.writeFile('prod_rescore.json', JSON.stringify(res,null,1))
} finally { await server.close() }
