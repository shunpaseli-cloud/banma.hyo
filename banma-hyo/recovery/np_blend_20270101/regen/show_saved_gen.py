
import sys
for f in sys.argv[1:]:
    t=open(f,encoding='utf-8',errors='replace').read().replace('\\n','\n')
    key="const OUT = '/home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/saved_box_scores_20261108_1221.json'"
    i=t.find(key)
    if i<0: continue
    print('FILE', f)
    print(t[max(0,i-2500):i+4500])
    break
