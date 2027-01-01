
import fs from 'fs';
import * as acorn from 'acorn';
import tsPlugin from 'acorn-typescript';
const Parser = acorn.Parser.extend(tsPlugin());
const calls = JSON.parse(fs.readFileSync('/workspace/banma-v2-rebuild/_recover_work/calls.json','utf8'));
function full(n, code){
  if(!n || typeof n!=='object') return null;
  switch(n.type){
    case 'Literal': return {t:'lit', v:n.value, re: n.regex ? n.regex.pattern : null, flags: n.regex ? n.regex.flags : null};
    case 'Identifier': return {t:'id', v:n.name};
    case 'TemplateLiteral': {
      const parts=[];
      for(let i=0;i<n.quasis.length;i++){ parts.push({s:n.quasis[i].value.cooked, r:n.quasis[i].value.raw}); if(i<n.expressions.length) parts.push({e:full(n.expressions[i],code)}); }
      return {t:'tpl', parts};
    }
    case 'TaggedTemplateExpression': return {t:'tagged', tag: code.slice(n.tag.start,n.tag.end), tpl: full(n.quasi, code)};
    case 'BinaryExpression': return {t:'bin', op:n.operator, l:full(n.left,code), r:full(n.right,code)};
    case 'CallExpression': {
      const callee = n.callee.type==='MemberExpression' ? {obj: full(n.callee.object,code), prop: n.callee.property.name ?? n.callee.property.value} : {name: n.callee.type==='Identifier'? n.callee.name : code.slice(n.callee.start,n.callee.end)};
      return {t:'call', callee, args: n.arguments.map(a=>full(a,code))};
    }
    case 'MemberExpression': return {t:'member', obj: full(n.object,code), prop: n.computed ? null : (n.property.name ?? n.property.value), idx: n.computed ? full(n.property,code) : null};
    case 'AwaitExpression': return {t:'await', a: full(n.argument,code)};
    case 'ParenthesizedExpression': return full(n.expression,code);
    case 'TSAsExpression': case 'TSNonNullExpression': case 'TSSatisfiesExpression': return full(n.expression,code);
    case 'ObjectExpression': {
      const props={};
      for(const p of n.properties){ if(p.type==='Property') props[p.key.name ?? p.key.value]=full(p.value,code); }
      return {t:'obj', props};
    }
    case 'ArrayExpression': return {t:'arr', els: n.elements.map(e=>full(e,code))};
    case 'UnaryExpression': return {t:'unary', op:n.operator, a: full(n.argument,code)};
    default: return {t:'other', type:n.type, src: code.slice(n.start,n.end)};
  }
}
function walk(node, cb){
  if(!node || typeof node!=='object') return;
  if(Array.isArray(node)){ for(const n of node) walk(n,cb); return; }
  if(node.type) cb(node);
  for(const k of Object.keys(node)){ if(k==='start'||k==='end'||k==='loc') continue; const v=node[k]; if(v && typeof v==='object') walk(v,cb); }
}
const out=[];
for(const [f,pos,name,inp] of calls){
  if(name!=='TS'){ out.push({f,pos,name,kind:'shell',command: inp.command ?? null}); continue; }
  const code=inp.code;
  let ast;
  try{ ast=Parser.parse(code,{ecmaVersion:'latest',sourceType:'module'}); }
  catch(e){ out.push({f,pos,name,kind:'parsefail',code}); continue; }
  const evs=[];
  walk(ast,(n)=>{
    if((n.type==='VariableDeclarator') && n.id.type==='Identifier') evs.push({start:n.start, kind:'decl', var:n.id.name, init: full(n.init,code)});
    if(n.type==='AssignmentExpression' && n.left.type==='Identifier') evs.push({start:n.start, kind:'assign', op:n.operator, var:n.left.name, init: full(n.right,code)});
    if(n.type==='CallExpression' && n.callee.type==='Identifier' && (n.callee.name==='writeFile'||n.callee.name==='shell')){
      const a=n.arguments[0];
      const props = a && a.type==='ObjectExpression' ? full(a,code).props : {};
      evs.push({start:n.start, kind:'call', callee:n.callee.name, props});
    }
    if(n.type==='ForOfStatement') evs.push({start:n.start, kind:'forof', src: code.slice(n.start, Math.min(n.end, n.start+300))});
  });
  evs.sort((a,b)=>a.start-b.start);
  out.push({f,pos,name,kind:'ts',evs});
}
fs.writeFileSync('/workspace/banma-v2-rebuild/_recover_work/parsed3.json', JSON.stringify(out));
console.log('ok', out.length);
