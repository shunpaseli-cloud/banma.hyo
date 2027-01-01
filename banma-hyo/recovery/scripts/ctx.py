import sys, re
# usage: ctx.py name window file...
name = sys.argv[1]; win = int(sys.argv[2])
for p in sys.argv[3:]:
    txt = open(p, errors='replace').read()
    idx = [m.start() for m in re.finditer(re.escape(name), txt)]
    print(f'##### {p} hits={len(idx)}')
    last = -10**9
    for i in idx:
        if i - last < win:
            continue
        last = i
        s = txt[max(0, i-win//3): i+win]
        print('---- @', i)
        print(s.replace('\\n', '\n')[:win+win//3])
