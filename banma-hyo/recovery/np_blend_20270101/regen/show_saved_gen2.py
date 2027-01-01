
import sys, json
f=sys.argv[1]
for ln, line in enumerate(open(f,encoding='utf-8',errors='replace'),1):
    if 'saved_box_scores_20261108_1221.json' in line and 'createServer' in line:
        try:
            o=json.loads(line)
        except Exception as e:
            print('nojson', ln); continue
        def walk(x):
            if isinstance(x, dict):
                for k,v in x.items():
                    if k in ('code','command','contents','script') and isinstance(v,str) and 'saved_box_scores' in v:
                        yield v
                    else:
                        yield from walk(v)
            elif isinstance(x, list):
                for v in x: yield from walk(v)
            elif isinstance(x, str) and 'saved_box_scores' in x and 'createServer' in x:
                yield x
        for s in walk(o):
            print('LINE', ln); print(s); print('=====END=====')
