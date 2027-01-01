import fs from 'node:fs/promises'
const ROOT='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
const {createServer}=await import(ROOT+'/node_modules/vite/dist/node/index.js')
const server=await createServer({root:ROOT,logLevel:'error',optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true}})
const P=JSON.parse(await fs.readFile('prod_features_1219_lp.json'))
const P9=JSON.parse(await fs.readFile(ROOT+'/src/data/learned_model_y_signals_p9.json'))
try{
 const LC=await server.ssrLoadModule('/src/learnCore.js')
 const fn=P['20261219-R03'].feat; const jc=fn.indexOf('jockey_count')
 for(const [rid,v] of Object.entries(P)){
  const line=[]
  for(const h of v.horses){
   const x29=h.x29.map(z=>z==null?NaN:z); const ex=h.extras.map(z=>z==null?NaN:z)
   const a=LC.applyModel(P9.rain_final.finish,[...x29,...ex])
   const z=[...x29]; z[jc]=0; const b=LC.applyModel(P9.rain_final.finish,[...z,...ex])
   const lp=v.lp_byHorse[rid+'-'+String(h.u).padStart(2,'0')]?.finish_score
   line.push(h.u+': lp='+lp?.toFixed(4)+' mine='+a.toFixed(4)+' jc0='+b.toFixed(4)+' jc='+x29[jc])
  }
  console.log(rid, v.method); console.log('  '+line.join('\n  '))
 }
} finally { await server.close() }
