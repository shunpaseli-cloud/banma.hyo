import re
cur=None; n=0
for l in open('/workspace/banma-hyo/recovery_replay_lambda2_run4/logs/shells.log',encoding='utf-8'):
    if l.startswith('## '): cur=l[3:8]; continue
    d=re.search(r'cd (\S+?)(?:;|&&| )',l); dd=d.group(1).split('/')[-1] if d else ''
    for m in re.finditer(r'python3\s+([\w./-]+\.py(?:[ \t]+[\w.]+)*)',l):
        if cur and int(cur)>=100: print(cur,dd[:28],m.group(1)[:90]); n+=1
print('n',n)
