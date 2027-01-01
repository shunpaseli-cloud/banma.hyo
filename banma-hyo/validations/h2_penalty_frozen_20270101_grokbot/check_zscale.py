# 確認: PL BOX が raw スコアと race-z スコアで変わるか（前向き、補正0）
import numpy as np
from common import *
races,R,F,FR,base,ZB=load()
fw=[k for k,rc in enumerate(races) if rc['date']>='2024-01-01']
sub=[races[k] for k in fw]
a=evaluate(sub,[base[k] for k in fw]); b=evaluate(sub,[ZB[k] for k in fw])
ch=[i for i in range(len(fw)) if a[4][i]!=b[4][i]]
from collections import Counter
print('zb_only hits',b[0].sum(),'roi',round(b[1].sum()/(len(fw)*600)*100,2),'zero',b[2].sum(),'box diff vs raw',len(ch),Counter(sub[i]['layer'] for i in ch), Counter(sub[i]['method'] for i in ch))
print(Counter((rc['layer'],rc['method']) for rc in sub))
print('raw sd ≥4歳平場 median', np.median([rc['sd'] for rc in sub if rc['method']=='age4_pl']))
