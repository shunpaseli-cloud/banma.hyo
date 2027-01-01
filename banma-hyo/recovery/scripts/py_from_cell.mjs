// usage: node py_from_cell.mjs FILE LINE OUTPREFIX  -> writes OUTi.py for each python heredoc / -c in the cell's shell commands (JS string decoded)
import fs from 'fs';
const [fn, ln, outp] = process.argv.slice(2);
const lines = fs.readFileSync(fn, 'utf8').split('\n');
const m = JSON.parse(lines[Number(ln) - 1]);
const cmds = [];
for (const x of m.message.content) {
  if (x.type !== 'tool_use') continue;
  const inp = x.input || {};
  if (typeof inp.command === 'string') cmds.push(inp.command);
  const code = inp.code;
  if (typeof code !== 'string') continue;
  // find shell({... command: <literal>
  const re = /command\s*:\s*/g; let mm;
  while ((mm = re.exec(code))) {
    let i = mm.index + mm[0].length; const q = code[i];
    if (q !== '`' && q !== '"' && q !== "'") continue;
    let j = i + 1; let raw = '';
    while (j < code.length) {
      const ch = code[j];
      if (ch === '\\') { raw += ch + code[j+1]; j += 2; continue; }
      if (ch === q) break;
      if (q === '`' && ch === '$' && code[j+1] === '{') {
        // capture ${...} balanced
        let depth = 0; let k = j;
        for (; k < code.length; k++) { if (code[k] === '{') depth++; else if (code[k] === '}') { depth--; if (depth === 0) break; } }
        raw += code.slice(j, k + 1); j = k + 1; continue;
      }
      raw += ch; j++;
    }
    let val;
    try { val = (0, eval)(q + raw + q); } catch (e) { val = raw; }
    cmds.push(val);
    re.lastIndex = j;
  }
}
let k = 0;
for (const c of cmds) {
  const re = /\bpython3?\b[^\n]*<<-?\s*(['"]?)([A-Za-z_]\w*)\1[^\n]*\n/g; let mm;
  while ((mm = re.exec(c))) {
    const tag = mm[2];
    const e = new RegExp('^[\\t]*' + tag + '[ \\t]*$', 'm');
    const rest = c.slice(mm.index + mm[0].length);
    const em = e.exec(rest);
    if (!em) continue;
    fs.writeFileSync(`${outp}${k++}.py`, rest.slice(0, em.index));
  }
}
console.log('cmds', cmds.length, 'py', k);
