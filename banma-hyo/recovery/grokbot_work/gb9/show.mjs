import fs from 'fs';
const dir='/workspace/banma-hyo/recovery/transcripts/grokbot/';
const [f, ...ls]=process.argv.slice(2);
const lines=fs.readFileSync(dir+f,'utf8').split('\n');
for (const L of ls.map(Number)){
  const l=lines[L-1];
  const m=JSON.parse(l);
  for(const c of m.message.content){
    if(c.type==='tool_use'){ console.log('=====',f,L,c.name); console.log((c.input.code||c.input.command||JSON.stringify(c.input))); }
    else if(c.type==='tool_result'){ console.log('===== RES',f,L); console.log(JSON.stringify(c.result).slice(0,2500)); }
  }
}
