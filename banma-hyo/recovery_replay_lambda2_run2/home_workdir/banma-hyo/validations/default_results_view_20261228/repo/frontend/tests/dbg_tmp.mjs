import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'
const server=await createServer({server:{middlewareMode:true}})
try{
const {dayInfo}=await server.ssrLoadModule('/src/lib/paginate.js')
const {default:RaceDetail}=await server.ssrLoadModule('/src/components/RaceDetail.jsx')
const {default:RaceCard}=await server.ssrLoadModule('/src/components/RaceCard.jsx')
const {predict}=await server.ssrLoadModule('/src/feedback.js')
const {buildRaceRecommendation}=await server.ssrLoadModule('/src/selectionReason.js')
const race=dayInfo('2026-11-07').races[0],preds=predict(race),rec=buildRaceRecommendation(race,preds)
const detail=renderToStaticMarkup(createElement(RaceDetail,{race,preds,rec})),card=renderToStaticMarkup(createElement(RaceCard,{race}))
for(const [n,h] of [['detail',detail],['card',card]]){const m=h.match(/<table|着順スコア|past_form|寄与|λ|feature|牽引力/g);console.log(n,m)}
const i=(detail+card).search(/<table|着順スコア|past_form|寄与|λ|feature|牽引力/);console.log((detail+card).slice(Math.max(0,i-300),i+200))
}finally{await server.close()}
