// usage: node extract_wf.mjs SID LINE OUTDIR -> writes writeFile contents and python scripts written by writeFile
import fs from 'fs';
const [sid, ln, outd] = process.argv.slice(2);
const fn = `/workspace/banma-hyo/recovery/transcripts/main_lambda/subagents/${sid}.txt`;
const lines = fs.readFileSync(fn, 'utf8').split('\n');
const m = JSON.parse(lines[Number(ln) - 1]);
let k = 0;
for (const x of m.message.content) {
  if (x.type !== 'tool_use') continue;
  const code = (x.input && (x.input.code || x.input.command)) || '';
  const re = /writeFile\s*\(\s*\{\s*path\s*:\s*/g; let mm;
  while ((mm = re.exec(code))) {
    let i = mm.index + mm[0].length;
    // read path literal
    const readLit = (i, isRaw = false) => {
      const q = code[i];
      if (q !== '`' && q !== '"' && q !== "'") return null;
      let j = i + 1; let raw = '';
      while (j < code.length) {
        const ch = code[j];
        if (ch === '\\') { raw += isRaw ? '\\\\' + (code[j+1] === '\\' ? '\\\\' : code[j+1]) : ch + code[j+1]; j += 2; continue; }
        if (ch === q) break;
        if (q === '`' && ch === '$' && code[j+1] === '{') {
          let depth = 0; let kk = j;
          for (; kk < code.length; kk++) { if (code[kk] === '{') depth++; else if (code[kk] === '}') { depth--; if (depth === 0) break; } }
          raw += code.slice(j, kk + 1); j = kk + 1; continue;
        }
        raw += ch; j++;
      }
      let val; try { val = (0, eval)(q + raw + q); } catch (e) { val = null; }
      return [val, j + 1];
    };
    const p = readLit(i);
    const ci = code.indexOf('contents', i);
    if (ci < 0) continue;
    let cstart = code.indexOf(':', ci) + 1;
    while (/\s/.test(code[cstart])) cstart++;
    let contents = null;
    const lit = readLit(cstart);
    if (lit && lit[0] !== null) contents = lit[0];
    else {
      // identifier: find its assignment literal
      const idm = /^[A-Za-z_$][\w$]*/.exec(code.slice(cstart));
      if (idm) {
        const id = idm[0];
        const am = new RegExp('(?:const|let|var)\\s+' + id.replace(/\$/g, '\\$') + '(?:\\s*:[^=]+)?\\s*=\\s*').exec(code);
        if (am) {
          let s = am.index + am[0].length;
          const isRaw = code.startsWith('String.raw', s);
          if (isRaw) s += 'String.raw'.length;
          const l2 = readLit(s, isRaw);
          if (l2) contents = l2[0];
        }
      }
    }
    const path = p ? p[0] : '?';
    fs.writeFileSync(`${outd}/${sid}_${ln}_${k}.txt`, contents ?? '');
    console.log(k, path, contents === null ? 'NULL' : contents.length);
    k++;
  }
}
