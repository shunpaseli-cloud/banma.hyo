import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'
const server=await createServer({server:{middlewareMode:true}})
const {dayInfo}=await server.ssrLoadModule('/src/lib/paginate.js')
const {predict}=await server.ssrLoadModule('/src/model.js').catch(()=>({}))
const mods=Object.keys(server.config?{}:{})
const RD=(await server.ssrLoadModule('/src/components/RaceDetail.jsx')).default
const RC=(await server.ssrLoadModule('/src/components/RaceCard.jsx')).default
await server.close()
