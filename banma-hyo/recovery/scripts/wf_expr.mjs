import fs from 'fs';
import ts from '/exec-daemon/node_modules/typescript/lib/typescript.js';
const [file, lineNo, target, out] = process.argv.slice(2);
const o = JSON.parse(fs.readFileSync(file,'utf8').split('\n')[Number(lineNo)-1]);
let code='';
for (const c of o.message.content) if (c.type==='tool_use') code += (c.input.code||'')+'\n';
const sf = ts.createSourceFile('c.ts', code, ts.ScriptTarget.ES2022, true, ts.ScriptKind.TS);
let found=null;
function walk(n){ if (ts.isCallExpression(n) && /writeFile$/.test(n.expression.getText(sf)) && n.arguments[0] && ts.isObjectLiteralExpression(n.arguments[0])) {
  const props = n.arguments[0].properties; let p=null, c=null;
  for (const pr of props) if (ts.isPropertyAssignment(pr)) { if (pr.name.getText(sf)==='path') p=pr.initializer; if (pr.name.getText(sf)==='contents') c=pr.initializer; }
  if (p && p.getText(sf).includes(target)) found={p, c};
 } ts.forEachChild(n, walk); }
walk(sf);
if (!found) { console.log('not found'); process.exit(1); }
let pathExpr = found.p.getText(sf);
let val;
try { val = eval(found.c.getText(sf)); } catch(e) { console.log('eval fail', e.message, 'contents ident?', found.c.getText(sf).slice(0,80)); process.exit(2); }
if (typeof val !== 'string') { console.log('not string'); process.exit(3); }
fs.writeFileSync(out, val); console.log(val.length, out);
