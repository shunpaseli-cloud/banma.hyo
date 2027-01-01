
import json, sys, os
roots=sys.argv[1:]
seen=set()
for root in roots:
    for dp,dn,fn in os.walk(root):
        for f in fn:
            p=os.path.join(dp,f)
            try: lines=open(p,encoding='utf-8',errors='replace').read().split('\n')
            except Exception: continue
            for i,line in enumerate(lines):
                if 'Read-only dump of production box scores' not in line: continue
                try: o=json.loads(line)
                except Exception: o=None
                strs=[]
                def walk(x):
                    if isinstance(x, dict):
                        for v in x.values(): walk(v)
                    elif isinstance(x, list):
                        for v in x: walk(v)
                    elif isinstance(x, str) and 'Read-only dump' in x:
                        strs.append(x)
                if o is not None: walk(o)
                for s in strs:
                    j=s.find('// Read-only dump')
                    seg=s[j:]
                    # cut at end of script: look for common terminators
                    ends=[seg.find(t) for t in ['\nEOF', "\n'\n", 'console.log(r.stdout'] if seg.find(t)>0]
                    e=min(ends) if ends else len(seg)
                    seg=seg[:e]
                    h=hash(seg)
                    if h in seen: continue
                    seen.add(h)
                    print('FILE', p, 'LINE', i+1, 'len', len(seg), 'role', o.get('role') if o else '')
                    if 'writeFile' in seg or len(seg)>2500:
                        out='/workspace/banma-hyo/recovery/np_blend_20270101/regen/saved_gen_candidate_%d.mjs' % len(seen)
                        open(out,'w').write(seg)
                        print('  saved', out)
