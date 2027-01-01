#!/usr/bin/env python3
"""型ごとの入れ替え試算: 型に合う4〜7位（BOX外）の最上位馬をBOXの3頭目（BOX内で最もスコアが低い馬）と入れ替える。
着順・払戻は保存済みのものだけを使う。"""
import pandas as pd, numpy as np, json, itertools
OUT='/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/'
h=pd.read_pickle(OUT+'horse_dataset_rr.pkl')
race=pd.read_csv(OUT+'race_dataset.csv')
race['pays_l']=race.pays.map(json.loads)

box=h[h.in_box==1]
boxsets=box.groupby('rid').umaban.apply(lambda s: frozenset(s.astype(int))).to_dict()
third=box.sort_values(['rid','model_rank']).groupby('rid').tail(1).set_index('rid').umaban.astype(int).to_dict()
out=h[(h.in_box==0)&h.model_rank.between(4,7)].copy()

def rr_top(c,k):
    return lambda d: d[c+'_rr']<=k
TYPES={
 'T00_基準のまま': None,
 'T01_4位を無条件': lambda d: d.model_rank==4,
 'T02_前走タイム差レース内1-3位': rr_top('pt_prev_margin',3),
 'T03_前走タイム差レース内1-2位': rr_top('pt_prev_margin',2),
 'T04_前走走破タイムレース内1-3位': rr_top('pt_prev_time',3),
 'T05_前走走破タイムレース内1-2位': rr_top('pt_prev_time',2),
 'T06_水分補正タイム指数前走1-3位': rr_top('ti_last1',3),
 'T07_水分補正タイム指数前走1-2位': rr_top('ti_last1',2),
 'T08_水分補正タイム指数近5走平均1-3位': rr_top('ti_mean5',3),
 'T09_相手補正成績近5走1-3位': rr_top('perf_adj5',3),
 'T10_調子順位1-3位': rr_top('form_rank',3),
 'T11_前走3着内': lambda d: d.prev_finish<=3,
 'T12_減量あり': lambda d: d.red_any==1,
 'T13_クラス降級': lambda d: d.class_drop==1,
 'T14_騎手3着内率レース内1-3位': rr_top('j_top3_sh',3),
 'T15_乗り替わりなし': lambda d: d.jockey_change==0,
 'T16_斤量増えていない': lambda d: d.sled_diff<=0,
 'T17_4位かつ前走タイム差1-3位': lambda d: (d.model_rank==4)&(d.pt_prev_margin_rr<=3),
 'T18_4位かつ前走走破タイム1-3位': lambda d: (d.model_rank==4)&(d.pt_prev_time_rr<=3),
 'T19_4位かつ水分補正タイム指数前走1-3位': lambda d: (d.model_rank==4)&(d.ti_last1_rr<=3),
 'T20_4-5位かつ前走走破タイム1-3位': lambda d: (d.model_rank<=5)&(d.pt_prev_time_rr<=3),
 'T21_4-5位かつ水分補正タイム指数前走1-3位': lambda d: (d.model_rank<=5)&(d.ti_last1_rr<=3),
 'T22_前走走破タイム1-3位かつ前走タイム差1-3位': lambda d: (d.pt_prev_time_rr<=3)&(d.pt_prev_margin_rr<=3),
 'T23_5位を無条件': lambda d: d.model_rank==5,
}

def evaluate(bs, pays):
    pay=0.0
    for combo,p in pays:
        if frozenset(combo)==bs: pay=float(p); break
    return int(pay>0), pay

# sanity: baseline reproduction
chk=[evaluate(boxsets[r.rid], r.pays_l) for r in race.itertuples()]
assert sum(x[0] for x in chk)==int(race.hit.sum())==456
assert sum(x[1] for x in chk)==race.pay.sum()

placed=h[h.top3==1].groupby('rid').umaban.apply(set).to_dict()
rows=[]
for tname,fn in TYPES.items():
    if fn is None:
        pick={}
    else:
        c=out[fn(out).fillna(False).astype(bool)]
        c=c.sort_values(['rid','model_rank'])
        pick=c.groupby('rid').head(1).set_index('rid')[['umaban','model_rank']].astype(int).to_dict('index')
    for r in race.itertuples():
        bs=boxsets[r.rid]; swapped=0; newu=np.nan; newrk=np.nan
        if r.rid in pick:
            newu=pick[r.rid]['umaban']; newrk=pick[r.rid]['model_rank']
            bs=frozenset((set(bs)-{third[r.rid]})|{newu}); swapped=1
        hit,pay=evaluate(bs,r.pays_l)
        inv=len(set(bs)&placed.get(r.rid,set()))
        rows.append(dict(type=tname,rid=r.rid,date=r.date,year=r.year,half=r.half,layer=r.layer,band_official=r.band_official,band_prerace=r.band_prerace,
                         swapped=swapped,new_umaban=newu,new_rank=newrk,box='-'.join(map(str,sorted(bs))),hit=hit,pay=pay,zero=int(inv==0),involved=inv))
R=pd.DataFrame(rows)
R.to_csv(OUT+'swap_race_level.csv',index=False)

def metrics(d):
    n=len(d)
    return dict(races=n,hits=int(d.hit.sum()),hit_rate=round(d.hit.mean()*100,2) if n else np.nan,
                roi=round(d.pay.sum()/(600*n)*100,2) if n else np.nan,zero=int(d.zero.sum()),swapped=int(d.swapped.sum()))
agg=[]
for tname,d in R.groupby('type'):
    base=R[R.type=='T00_基準のまま'].set_index('rid')
    dd=d.set_index('rid')
    def add(scope,grp,sub):
        m=metrics(sub); b=metrics(base.loc[sub.rid])
        m.update(scope=scope,group=grp,type=tname,d_hits=m['hits']-b['hits'],d_roi=round(m['roi']-b['roi'],2),d_zero=m['zero']-b['zero'],
                 gained=int(((sub.set_index('rid').hit==1)&(base.loc[sub.rid].hit==0)).sum()),lost=int(((sub.set_index('rid').hit==0)&(base.loc[sub.rid].hit==1)).sum()))
        agg.append(m)
    add('全体','全体',d)
    for L,s in d.groupby('layer'): add('層',L,s)
    for y,s in d.groupby('year'): add('年',str(y),s)
    for hf,s in d.groupby('half'): add('半期',hf,s)
    for bnd,s in d.groupby('band_official'): add('水分帯_公式当日',bnd,s)
    for bnd,s in d.groupby('band_prerace'): add('水分帯_発走前',bnd,s)
    for (L,bnd),s in d.groupby(['layer','band_official']): add('層×水分帯_公式当日',f'{L}|{bnd}',s)
A=pd.DataFrame(agg)
A.to_csv(OUT+'swap_metrics_by_slice.csv',index=False)
pd.set_option('display.width',250)
t=A[A.scope=='全体'][['type','swapped','hits','hit_rate','roi','zero','d_hits','d_roi','d_zero','gained','lost']].sort_values('d_hits',ascending=False)
print(t.to_string(index=False))
print(A[(A.scope=='半期')].pivot(index='type',columns='group',values='d_hits').to_string())
print(A[(A.scope=='年')].pivot(index='type',columns='group',values='d_hits').to_string())
print(A[(A.scope=='層')].pivot(index='type',columns='group',values='d_hits').to_string())
