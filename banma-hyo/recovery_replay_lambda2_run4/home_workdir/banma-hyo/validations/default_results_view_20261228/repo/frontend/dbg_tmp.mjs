import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'
import {renderResolved} from './tests/render-resolved.mjs'
const server=await createServer({optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true,hmr:false}})
const {default:App}=await server.ssrLoadModule('/src/App.jsx')
const {default:CR}=await server.ssrLoadModule('/src/components/ConfidenceResults.jsx')
const {snapshotRows}=await server.ssrLoadModule('/src/predictionSnapshot.js')
globalThis.location={search:'',href:'https://example.test/'}
const app=await renderResolved(createElement(App))
console.log('app', (app.match(/data-results-entries=/g)||[]).length, (app.match(/data-race-id=/g)||[]).length)
console.log('rows', snapshotRows('2026-12-28').length)
const full=renderToStaticMarkup(createElement(CR,{date:'2026-12-28',detailsOpen:true}))
console.log('full', (full.match(/data-results-entries=/g)||[]).length)
await server.close()
