
import fs from 'fs';
import * as acorn from 'acorn';
import tsPlugin from 'acorn-typescript';
const Parser = acorn.Parser.extend(tsPlugin());
const calls = JSON.parse(fs.readFileSync('/workspace/banma-v2-rebuild/_recover_work/calls.json','utf8'));
function full(n, code){
  if(!n || typeof n!=='object') return null;
  switch(n.type){
    case 'Literal': return {t:'lit', v:n.value};
    case 'Identifier': return {t:'id', v:n.name};
    case 'TemplateLiteral': {
      const parts=[];
      for(let i=0;i<n.quasis.length;i++){ parts.push({s:n.quasis[i].value.cooked, r:n.quasis[i].value.raw}); if(i<n.expressions.length) parts.push({e:full(n.expressions[i],code)}); }
      return {t:'tpl', parts};
    }
    case 'TaggedTemplateExpression': return {t:'tagged', tag: code.slice(n.tag.start,n.tag.end), tpl: full(n.quasi, code)};
    case 'BinaryExpression': return {t:'bin', op:n.operator, l:full(n.left,code), r:full(n.right,code)};
    case 'CallExpression': {
      const callee = n.callee.type==='MemberExpression' ? {obj: full(n.callee.object,code), prop: n.callee.property.name ?? n.callee.property.value, opt:n.optional} : {name: n.callee.type==='Identifier'? n.callee.name : code.slice(n.callee.start,n.callee.end)};
      return {t:'call', callee, args: n.arguments.map(a=>full(a,code))};
    }
    case 'MemberExpression': return {t:'member', obj: full(n.object,code), prop: n.property.name ?? n.property.value, computed:n.computed};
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
    case 'ConditionalExpression': return {t:'cond', c: full(n.test,code), a: full(n.consequent,code), b: full(n.alternate,code)};
    default: return {t:'other', type:n.type, src: code.slice(n.start,n.end)};
  }
}
const out=[];
for(const [f,pos,name,inp] of calls){
  if(name!=='TS'){ out.push({f,pos,name,kind:'shell',command: inp.command ?? null}); continue; }
  const code=inp.code;
  let ast;
  try{ ast=Parser.parse(code,{ecmaVersion:'latest',sourceType:'module'}); }
  catch(e){ out.push({f,pos,name,kind:'parsefail',code}); continue; }
  const stmts=[];
  for(const st of ast.body){
    if(st.type==='VariableDeclaration'){
      for(const d of st.declarations){ if(d.id.type==='Identifier') stmts.push({kind: st.kind, var:d.id.name, init: full(d.init,code)}); else stmts.push({kind:'otherdecl', src: code.slice(st.start,st.end)}); }
    } else if(st.type==='ExpressionStatement'){
      let ex=st.expression; if(ex.type==='AwaitExpression') ex=ex.argument;
      if(ex.type==='AssignmentExpression' && ex.left.type==='Identifier') stmts.push({kind:'assign', op: ex.operator, var: ex.left.name, init: full(ex.right,code)});
      else if(ex.type==='CallExpression') stmts.push({kind:'expr', call: full(ex,code)});
      else stmts.push({kind:'stmt', src: code.slice(st.start,st.end)});
    } else stmts.push({kind:'stmt', src: code.slice(st.start,st.end)});
  }
  out.push({f,pos,name,kind:'ts',stmts});
}
fs.writeFileSync('/workspace/banma-v2-rebuild/_recover_work/parsed2.json', JSON.stringify(out));
console.log('ok', out.length);
