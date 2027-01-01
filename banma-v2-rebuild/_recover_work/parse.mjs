
import fs from 'fs';
import * as acorn from 'acorn';
import tsPlugin from 'acorn-typescript';
const Parser = acorn.Parser.extend(tsPlugin());
const calls = JSON.parse(fs.readFileSync('/workspace/banma-v2-rebuild/_recover_work/calls.json','utf8'));
const out=[];
let fails=0;
function walk(node, cb, parent=null){
  if(!node || typeof node!=='object') return;
  if(Array.isArray(node)){ for(const n of node) walk(n,cb,parent); return; }
  if(node.type) cb(node,parent);
  for(const k of Object.keys(node)){ if(k==='start'||k==='end'||k==='loc') continue; const v=node[k]; if(v && typeof v==='object') walk(v,cb,node); }
}
for(const [f,pos,name,inp] of calls){
  const code = inp.code ?? inp.command ?? null;
  if(code==null) continue;
  if(name!=='TS'){ out.push({f,pos,name,kind:'shell',command:code, cwd: inp.working_directory||null}); continue; }
  let ast;
  try{ ast = Parser.parse(code,{ecmaVersion:'latest',sourceType:'module'}); }
  catch(e){ fails++; out.push({f,pos,name,kind:'parsefail',err:String(e),code}); continue; }
  const events=[];
  walk(ast,(n)=>{
    if(n.type==='VariableDeclarator' && n.id.type==='Identifier' && n.init){
      events.push({start:n.start, kind:'decl', var:n.id.name, init: summarize(n.init, code)});
    }
    if(n.type==='AssignmentExpression' && n.left.type==='Identifier'){
      events.push({start:n.start, kind:'assign', var:n.left.name, op:n.operator, init: summarize(n.right, code)});
    }
    if(n.type==='CallExpression'){
      const callee = n.callee.type==='Identifier'? n.callee.name : (n.callee.type==='MemberExpression' ? code.slice(n.callee.start,n.callee.end) : '');
      if(callee==='writeFile' || callee==='shell'){
        const a=n.arguments[0];
        const obj={};
        if(a && a.type==='ObjectExpression'){
          for(const p of a.properties){
            if(p.type!=='Property') continue;
            const key = p.key.name ?? p.key.value;
            obj[key]=summarize(p.value, code);
          }
        } else if(a) obj._arg = summarize(a, code);
        events.push({start:n.start, kind:'call', callee, args:obj});
      }
    }
  });
  events.sort((a,b)=>a.start-b.start);
  out.push({f,pos,name,kind:'ts',events});
}
function summarize(n, code){
  if(!n) return null;
  if(n.type==='Literal') return {t:'lit', v:n.value};
  if(n.type==='TemplateLiteral'){
    // pieces
    const parts=[];
    for(let i=0;i<n.quasis.length;i++){
      parts.push({s:n.quasis[i].value.cooked, r:n.quasis[i].value.raw});
      if(i<n.expressions.length) parts.push({e:summarize(n.expressions[i],code)});
    }
    return {t:'tpl', parts, raw: n.expressions.length? undefined: undefined};
  }
  if(n.type==='Identifier') return {t:'id', v:n.name};
  if(n.type==='BinaryExpression' && n.operator==='+') return {t:'add', l:summarize(n.left,code), r:summarize(n.right,code)};
  if(n.type==='TaggedTemplateExpression') return {t:'tagged', tag: code.slice(n.tag.start,n.tag.end), tpl: summarize(n.quasi, code)};
  return {t:'other', type:n.type, src: code.slice(n.start,n.end)};
}
fs.writeFileSync('/workspace/banma-v2-rebuild/_recover_work/parsed.json', JSON.stringify(out));
console.log('records',out.length,'fails',fails);
