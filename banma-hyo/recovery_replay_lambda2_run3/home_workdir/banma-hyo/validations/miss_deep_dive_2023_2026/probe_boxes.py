import sys, pickle, importlib.util as _iu
sys.path.insert(0,'/workspace/banma_moisture_4band/scripts')
from m4 import *
import numpy as np, pandas as pd
exec(open("/workspace/banma_exp_age3_heavy_prevday/scripts/03_overlay_lib.py").read())
_sp=_iu.spec_from_file_location("kit_eval_v2",KIT+"eval.py"); KE=_iu.module_from_spec(_sp); _sp.loader.exec_module(KE)
P=pickle.load(open("/workspace/banma_moisture_4band/outputs/prod_repro.pkl","rb"))
print('Yo', len(Yo.rids), Yo.rids[0], Yo.rids[-1])
print('bY hits', P['hY'].sum())
# Y boxes vs dataset
df=pd.read_csv('/home/workdir/banma-hyo/validations/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig')
K=KE.Kit(); kr=K.races
print('kit', len(kr), kr.date.min(), kr.date.max())
# capture boxes by monkeypatching? simpler: reimplement run returning boxes
import itertools
_C=KE._C; _PERM=KE._PERM
def boxes_K(adj):
    out={}
    for (kind,n),(L,rows) in K.G.items():
        rr=rows; S=(K.base+adj)[rr]; U=K.u[rr]
        if kind=="TOP":
            key=(K.mem[rr]!=1)*1e9 - S + U*1e-9
            top=np.argsort(key,axis=1,kind="stable")[:,:3]
            box=np.sort(np.take_along_axis(U,top,1),axis=1)
        else:
            p=np.exp(S-S.max(1,keepdims=True)); p/=p.sum(1,keepdims=True); C=_C[n]; t=np.zeros((len(L),len(C)))
            for a,b,c in _PERM:
                pa,pb,pc=p[:,C[:,a]],p[:,C[:,b]],p[:,C[:,c]]
                t+=pa*pb/np.maximum(1-pa,1e-12)*pc/np.maximum(1-pa-pb,1e-12)
            bi=np.argmax(t,1); box=np.sort(U[np.arange(len(L))[:,None],C[bi]],axis=1)
        for j,i in enumerate(L): out[kr.rid.values[i]]=tuple(int(x) for x in box[j])
    return out
RMk=kr.set_index('rid')
kPREV=kr.pred_prevday_moisture.values.astype(float)
a1=K.adjustment(["z_class_up"],"O_normal",-1,0.25)/0.25
On=K.layer=="O_normal"; ri=K.feat.ri.values
prodwet=On & np.isin(kr.band_prev.values,["rain","heavy"])
wprod=np.where(prodwet,0.25,0.0)
g=prodwet & (kPREV>=2.5)
wv3=np.where(g,0.5,wprod)
b0=boxes_K(a1*wprod[ri]); b3=boxes_K(a1*wv3[ri])
print('O boxes differ v2 vs v3:', sum(b0[k]!=b3[k] for k in b0))
# compare with kit prod_box
kb={r:tuple(sorted(int(x) for x in str(b).split('-'))) for r,b in zip(kr.rid, kr.prod_box)}
print('v2 box == kit prod_box:', sum(b0[k]==kb[k] for k in b0 if kr.set_index('rid').layer[k]!='Y'), 'of', sum(1 for k in b0 if RMk.layer[k]!='Y'))
print('Y bY == kit prod_box:', sum(tuple(sorted(P['bY'][i]))==kb[r] for i,r in enumerate(Yo.rids)))
# involvement
G={rid:g for rid,g in df.groupby('race_id')}
def classify(rid, box):
    g=G[rid]
    top=set(g.loc[g.finish<=3,'umaban'])
    k=len(set(box)&top)
    # hit: trifecta box hit. Use payout? Use set equality unless dead heat.
    return k, len(top)
res=[]
for i,rid in enumerate(Yo.rids):
    if rid in G: res.append((rid,'Y')+classify(rid, P['bY'][i]))
for rid,bx in b3.items():
    if RMk.layer[rid]!='Y' and rid in G: res.append((rid,RMk.layer[rid])+classify(rid,bx))
R=pd.DataFrame(res, columns=['rid','lay','k','ntop'])
print(len(R)); print(pd.crosstab(R.k,R.ntop))
# snapshot boxes for later
import json, glob
S='/home/workdir/banma-hyo/validations/pred_20261228_draft/prod_snapshot/frontend/src/data/'
snap=json.load(open(S+'prediction_snapshot.json'))['races']
prod={}
for x in snap: prod[x['race_id']]=(x,'snap')
for f in sorted(glob.glob(S+'posthoc/posthoc_*.json')):
    for x in json.load(open(f))['races']: prod.setdefault(x['race_id'],(x,'posthoc'))
x=snap[5]
print([k for k in x.keys()])
print(json.dumps(x.get('predictions',[])[:1], ensure_ascii=False)[:800])
print(x.get('tickets'))
