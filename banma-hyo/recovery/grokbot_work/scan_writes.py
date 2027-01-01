import json,sys,re
for fn in sys.argv[1:]:
    print('#####',fn)
    for ln,line in enumerate(open(fn,encoding='utf-8'),1):
        line=line.strip()
        if not line.startswith('{'): continue
        m=json.loads(line)
        for c in m.get('message',m).get('content',[]):
            if c.get('type')!='tool_use': continue
            inp=c.get('input') or {}
            s=inp.get('code') or inp.get('command') or ''
            hits=[]
            for pat in [r'writeFile\(', r'cat\s*>', r'>>?\s*[\'"]?/?(home|workspace)', r'tee ', r'\.write\(', r'to_csv\(', r'open\([^)]*[\'"][wax]', r'sed -i', r'\bcp\b', r'mv ']:
                for mm in re.finditer(pat,s):
                    hits.append(s[max(0,mm.start()-60):mm.end()+90].replace('\n',' | '))
            if hits:
                print('-- line',ln,c.get('name'))
                for h in hits[:12]: print('    ',h)
