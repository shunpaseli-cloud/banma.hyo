import {createServer} from 'vite'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
const server=await createServer({optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true,hmr:false}})
try{
 const {dayInfo}=await server.ssrLoadModule('/src/lib/paginate.js')
 const {predict}=await server.ssrLoadModule('/src/feedback.js')
 const {buildRaceRecommendation}=await server.ssrLoadModule('/src/selectionReason.js')
 const {default:RaceDetail}=await server.ssrLoadModule('/src/components/RaceDetail.jsx')
 const {default:RaceCard}=await server.ssrLoadModule('/src/components/RaceCard.jsx')
 const race=dayInfo('2026-11-07').races[0],preds=predict(race),rec=buildRaceRecommendation(race,preds)
 const detail=renderToStaticMarkup(createElement(RaceDetail,{race,preds,rec})),card=renderToStaticMarkup(createElement(RaceCard,{race}))
 const re=/<table|着順スコア|past_form|寄与|λ|feature|牽引力/g
 console.log('detail', detail.match(re), 'card', card.match(re))
 const i=card.search(re); console.log(card.slice(Math.max(0,i-200), i+300))
} finally { await server.close() }
