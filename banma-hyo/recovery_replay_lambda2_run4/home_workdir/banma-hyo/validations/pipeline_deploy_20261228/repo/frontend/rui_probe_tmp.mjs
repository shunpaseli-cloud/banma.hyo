import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'
const memory=new Map();globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,String(v)),removeItem:k=>memory.delete(k)}
const server=await createServer({optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true}})
try{
const {dayInfo}=await server.ssrLoadModule('/src/lib/paginate.js')
const {predict}=await server.ssrLoadModule('/src/feedback.js')
const {buildRaceRecommendation}=await server.ssrLoadModule('/src/selectionReason.js')
const {default:RaceDetail}=await server.ssrLoadModule('/src/components/RaceDetail.jsx')
const {default:RaceCard}=await server.ssrLoadModule('/src/components/RaceCard.jsx')
const race=dayInfo('2026-11-07').races[0]
const preds=predict(race)
const rec=buildRaceRecommendation(race,preds)
const html=renderToStaticMarkup(createElement(RaceDetail,{race,preds,rec}))+renderToStaticMarkup(createElement(RaceCard,{race}))
const re=/<table|着順スコア|past_form|寄与|λ|feature|牽引力/g
let m; while((m=re.exec(html))){console.log('MATCH', m[0], JSON.stringify(html.slice(Math.max(0,m.index-200), m.index+200)))}
} finally {await server.close()}
