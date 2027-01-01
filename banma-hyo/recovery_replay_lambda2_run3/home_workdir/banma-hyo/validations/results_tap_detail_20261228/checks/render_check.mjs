import assert from 'node:assert/strict'




const memory=new Map();globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,String(v)),removeItem:k=>memory.delete(k)}
const server=await createServer({optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true,hmr:false}})
const out={}
try{
 const {default:Results}=await server.ssrLoadModule('/src/components/ConfidenceResults.jsx')
 const editorial=JSON.parse(await fs.readFile('src/data/editorial_comments.json'))
 const snap=JSON.parse(await fs.readFile('src/data/prediction_snapshot.json'))
 const html=renderToStaticMarkup(createElement(Results,{date:'2026-12-28',detailsOpen:true}))
 const closed=renderToStaticMarkup(createElement(Results,{date:'2026-12-28'}))
 assert.ok(!closed.includes('results-entries')&&!closed.includes('editorial-comment'),'closed by default')
 const blocks=html.split('<div class="disclosure-body">').slice(1)
 assert.equal(blocks.length,12)
 const counts={}
 for(const [i,b] of blocks.entries()){
  const no=i+1,id='20261228-R'+String(no).padStart(2,'0')
  const row=snap.races.find(r=>r.race_id===id)
  assert.ok(b.includes('馬場水分: 計算時 3.1%・公式実測 3.1%・推定 2.4%'),id+' moisture')
  const m=b.match(/data-results-entries="(\d+)"/);assert.ok(m,id+' entries');counts[no+'R']=+m[1]
  assert.ok(b.includes('印: ◎本命=1位'),id+' legend')
  assert.ok(b.includes('data-editorial-comment="'+id+'"'),id+' editorial')
  assert.ok(b.includes(editorial[id].replace(/&/g,'&amp;'))||b.includes(editorial[id]),id+' editorial text')
  assert.ok(b.indexOf('editorial-comment')<b.indexOf('<h3>選定理由</h3>'),id+' editorial first')
  assert.equal((b.match(/class="horse-comment"/g)||[]).length,3,id+' reasons kept')
  assert.equal((b.match(/class="comment-mark"/g)||[]).length,3)
  const box=b.match(/class="results-box-marked"[^>]*>([\s\S]*?)<\/p>/)[1]
  for(const h of row.selection_meta.top3)assert.ok(box.includes(h.name))
  assert.ok(/[◎◯▲△☆]/.test(box),id+' box marks')
  assert.ok(b.includes('kinso-date'),id+' dated form')
  assert.ok(/\d+月\d+日/.test(b),id+' month-day')
  assert.ok(/\d+分\d+秒\d/.test(b),id+' time')
  for(const bad of ['results-box-tickets','三連単BOX6券','自信度算出','共通版','公式確定発表時刻','結果出典','past_form','box-method','selection_comment'])assert.ok(!b.includes(bad),id+' removed '+bad)
 }
 assert.equal(counts['1R'],9);assert.equal(counts['5R'],10);assert.equal(counts['9R'],10)
 assert.equal((closed.match(/data-results-tap/g)||[]).length,24)
 out.dec28=counts
 // approved comments verbatim
 const approved={1:'西謙一に乗り替わってから',4:'馬名からして主張の強い',5:'軸の2番ホクセイキレイズキがとにかく分かりやすい',9:'5〜8歳の牡馬9頭が'}
 for(const [n,s] of Object.entries(approved))assert.ok(editorial['20261228-R'+String(n).padStart(2,'0')].startsWith(s))
 // past and posthoc dates
 for(const d of ['2026-11-06','2026-11-14','2026-11-15','2026-12-12','2026-12-19','2026-12-21','2026-12-27']){
  const h=renderToStaticMarkup(createElement(Results,{date:d,detailsOpen:true}))
  out[d]={entries:(h.match(/data-results-entries=/g)||[]).length,details:(h.match(/disclosure-body/g)||[]).length,moisture:(h.match(/data-results-moisture=/g)||[]).length,editorial:(h.match(/editorial-comment/g)||[]).length}
 }
 console.log(JSON.stringify({pass:true,...out},null,1))
} finally { await server.close() }
