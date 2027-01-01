
import pandas as pd, numpy as np, ast
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 400); pd.set_option('display.max_columns', 40)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
RB='/home/workdir/banma-v2-rebuild/experiments/outputs/'
V='/home/workdir/banma-hyo/validations/'
base=pd.read_csv(V+'adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
rb=pd.read_csv(V+'fourth_horse_addon_20270101/race_base_outcomes.csv')
print('base hits', base.hit.sum(), 'rb hits', rb.hit.sum(), 'rb cols ok')
R=rb[['rid','date','layer','half','band_official','band_prerace','box','hit','pay','zero','pays','top3set','deadheat']].copy()
def parse(x):
    try: return ast.literal_eval(x)
    except: return []
R['pays_l']=R.pays.apply(parse)
R['top3_l']=R.top3set.apply(parse)
print('sample pays', R.pays_l.iloc[1], R.top3_l.iloc[1])
# check baseline box equals production
print('box equal base vs rb', (base.set_index('rid').box.astype(str)==rb.set_index('rid').box.astype(str)).mean())

def judge_box(df, boxcol):
    hits=[];pays=[];ks=[]
    for bx, pl, t3 in zip(df[boxcol], df.pays_l, df.top3_l):
        s=set(int(x) for x in bx)
        p=sum(y for combo,y in pl if set(int(c) for c in combo)==s)
        hits.append(int(p>0)); pays.append(p)
        ks.append(len(s & set(int(x) for x in t3)))
    return np.array(hits), np.array(pays), np.array(ks)

def boxes_from_scores(sc):
    d=sc.sort_values(['rid','score','umaban'],ascending=[True,False,True]).groupby('rid').head(3)
    return d.groupby('rid').umaban.apply(lambda s: sorted(int(x) for x in s))

models={}
p2=pd.read_csv(RB+'phase2_gate_bag_scores.csv.gz')
models['P2_gate_bag_rankblend']=p2[p2.model=='P2_gate_bag_rankblend']
p4=pd.read_csv(RB+'phase4_scores.csv.gz')
for mname in ['P4_layer_rule','NP_P2_gate']:
    models[mname]=p4[p4.model==mname]
pt=pd.read_csv(RB+'phase4_time_rule_scores.csv.gz')
models['NP_P3_rank_time_bag']=pt[pt.model=='NP_P3_rank_time_bag']
for f,mn in [('phase5y_rule_scores.csv.gz',None),('phase5y2_rule_scores.csv.gz',None),('phase5y3_rule_scores.csv.gz','P5_young_rule3')]:
    d=pd.read_csv(RB+f)
    print(f, d.model.value_counts().to_dict())
    if mn: models[mn]=d[d.model==mn]
    else:
        for m in d.model.unique():
            if 'rule' in m.lower() and 'P4' not in m: models[m]=d[d.model==m]

recs=[]
for mn,sc in models.items():
    s3=sc[sc.split.str.startswith('Split3_Fold')]
    bx=boxes_from_scores(s3)
    df=R[R.rid.isin(bx.index)].copy()
    df['mbox']=df.rid.map(bx)
    h,p,k=judge_box(df,'mbox')
    df['m_hit']=h; df['m_pay']=p; df['m_k']=k; df['m_zero']=(k==0).astype(int)
    bh,bp,bk=judge_box(df,'box_l') if 'box_l' in df else (None,None,None)
    df['model']=mn
    recs.append(df)
    print(mn, 'races', len(df), 'hits', h.sum(), 'roi %.2f'%(p.sum()/(600*len(df))*100), 'zero', (k==0).sum())
A=pd.concat(recs)
A['box_l']=A.box.apply(lambda x: [int(v) for v in str(x).split('-')])
bh,bp,bk=judge_box(A[A.model==A.model.iloc[0]],'box_l')
print('baseline recomputed from box:', bh.sum(), bp.sum())
A.to_pickle(OUT+'_model_race_level.pkl')
