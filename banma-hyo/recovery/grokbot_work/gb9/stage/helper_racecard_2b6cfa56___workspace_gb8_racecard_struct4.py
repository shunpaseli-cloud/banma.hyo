import re,sys
for f in sys.argv[1:]:
    t=open(f,encoding='utf-8',errors='ignore').read()
    print('#####',f)
    for k in ['取消','除外']:
        for m in re.finditer(k,t):
            print('--',k, repr(re.sub(r'\s+',' ',t[max(0,m.start()-300):m.end()+150])))
    for m in re.finditer(r'<td class="odds_weight"[^>]*>(.*?)</td>',t,re.S):
        s=re.sub(r'\s+',' ',m[1]).strip()
        if s: print('OW:', s[:200])
