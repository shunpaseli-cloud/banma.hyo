#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""≥4歳平場の回収率が低い原因の分解（読み取り専用入力、出力はこのフォルダのみ・既存ファイルは上書きしない）。"""
import json, os, re, sys
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'; OUT=f'{V}/age4plus_flat_fix_20270101'
def save(df, name):
    p=f'{OUT}/{name}'
    if os.path.exists(p): raise SystemExit(f'exists, not overwriting: {p}')
    df.to_csv(p, index=False, encoding='utf-8-sig')

RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
assert (RD.rid.values==B.rid.values).all()
RD['hit']=B.hit.values; RD['pay']=B.pay.values; RD['zero']=B.zero.values; RD['box']=B.box.values
E=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_races_enriched.pkl').set_index('rid')
RD['race_cond']=RD.rid.map(E.race_cond); RD['field']=RD.rid.map(E.field)
RD['trifecta_pay']=RD.rid.map(E.trifecta_pay)
def cls(s):
    if not isinstance(s,str): return '不明'
    t=s.replace('\n',' ')
    m=re.search(r'([ＡＢＣ]\d(?:[－\-]\d)?)', t)
    if m: return m.group(1).replace('－','-')
    if 'オープン' in t: return 'オープン'
    return 'その他'
RD['klass']=RD.race_cond.map(cls)
RD['pays_l']=RD.pays.map(lambda s:[(frozenset(int(x) for x in c),float(y)) for c,y in json.loads(s)])
RD['top3_l']=RD.top3set.map(lambda s:frozenset(json.loads(s)))
RD['period']=np.where(RD.date>='2024-01-01','前向き2024-2026','2023')

# 斤量（ソリ重量）: 発走前の出馬表記載値
A=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv',encoding='utf-8-sig')
A=A[A.rid.isin(set(RD.rid))]
H=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
Hs=H.merge(A[['rid','umaban','pre_sled_kg','pre_burden_raw']],on=['rid','umaban'],how='left')
print('sled coverage', Hs.pre_sled_kg.notna().mean().round(4), 'burden', Hs.pre_burden_raw.notna().mean().round(4))
Hs['sled']=pd.to_numeric(Hs.pre_sled_kg,errors='coerce')
g=Hs.groupby('rid').sled
W=pd.DataFrame(dict(sled_spread=g.max()-g.min(), sled_std=g.std()))
# BOX内の斤量差
boxmap=dict(zip(RD.rid,RD.box))
Hs['in_box']=[int(u) in set(int(x) for x in boxmap[r].split('-')) for r,u in zip(Hs.rid,Hs.umaban)]
gb=Hs[Hs.in_box].groupby('rid').sled
W['box_sled_spread']=gb.max()-gb.min()
RD=RD.merge(W,left_on='rid',right_index=True,how='left')

def metrics(d):
    n=len(d); h=int(d.hit.sum()); pay=float(d.pay.sum()); st=n*600
    hp=d.pay[d.hit==1]
    o=np.sort(d.pay.values)[::-1][:3]
    return dict(races=n,hits=h,hit_rate=round(h/n*100,2) if n else None,roi=round(pay/st*100,2) if n else None,
        avg_pay_hit=round(hp.mean(),0) if h else None,median_pay_hit=round(hp.median(),0) if h else None,
        avg_trifecta_pay=round(d.trifecta_pay.mean(),0), zero=int(d.zero.sum()), zero_rate=round(d.zero.mean()*100,2) if n else None,
        roi_ex_top3=round((pay-o.sum())/((n-min(3,n))*600)*100,2) if n>3 else None)

rows=[]
for per in ['2023','前向き2024-2026','全期間']:
    dd=RD if per=='全期間' else RD[RD.period==per]
    for L in ['≤3歳','≥4歳平場','重賞','全体']:
        x=dd if L=='全体' else dd[dd.layer==L]
        rows.append(dict(period=per,layer=L,**metrics(x)))
T1=pd.DataFrame(rows); save(T1,'analysis_layer_hit_vs_payout.csv'); print(T1.to_string())

# 年別
rows=[]
for y in sorted(RD.year.unique()):
    for L in ['≤3歳','≥4歳平場','重賞']:
        x=RD[(RD.year==y)&(RD.layer==L)]
        rows.append(dict(year=y,layer=L,**metrics(x)))
T=pd.DataFrame(rows); save(T,'analysis_layer_by_year.csv'); print(T.to_string())

# 分解: 回収率 = 的中率 × 平均配当/600。≥4歳平場 と ≤3歳 の差を要因分解（前向き）
fw=RD[RD.period=='前向き2024-2026']
def dec(a,b):
    ma=metrics(fw[fw.layer==a]); mb=metrics(fw[fw.layer==b])
    ha,hb=ma['hit_rate']/100, mb['hit_rate']/100; pa,pb=ma['avg_pay_hit'], mb['avg_pay_hit']
    # ROI_a - ROI_b = (ha-hb)*pb/6 + hb*(pa-pb)/6 + (ha-hb)*(pa-pb)/6
    return dict(compare=f'{a} vs {b}', roi_a=ma['roi'], roi_b=mb['roi'], hit_rate_a=ma['hit_rate'], hit_rate_b=mb['hit_rate'],
                avg_pay_a=pa, avg_pay_b=pb, hit_rate_effect=round((ha-hb)*pb/6*100,2), payout_effect=round(hb*(pa-pb)/6*100,2),
                interaction=round((ha-hb)*(pa-pb)/6*100,2))
T=pd.DataFrame([dec('≥4歳平場','≤3歳'),dec('≥4歳平場','全体')]); save(T,'analysis_roi_decomposition_forward.csv'); print(T.to_string())

# 着順別の抜け方（前向き、層別）
FB=pd.read_csv(f'{V}/finish_position_breakdown_20270101/race_level.csv',encoding='utf-8-sig')
MD=pd.read_csv(f'{V}/finish_position_breakdown_20270101/missed_horses_detail.csv',encoding='utf-8-sig')
print('FB cols', list(FB.columns)); print('MD cols', list(MD.columns))
FBf=FB[FB.date>='2024-01-01']
rows=[]
for L in ['≤3歳','≥4歳平場','重賞','全体']:
    x=FBf if L=='全体' else FBf[FBf.layer==L]
    miss=x[x.hit==0]
    r=dict(layer=L,races=len(x),hits=int(x.hit.sum()),hit_rate=round(x.hit.mean()*100,2),misses=len(miss))
    for c in ['1着馬だけ外した','2着馬だけ外した','3着馬だけ外した','2頭外した','3頭とも外した']:
        k=int((miss.cause==c).sum()); r[c]=k; r[c+'_share']=round(k/len(miss)*100,2) if len(miss) else None
    rows.append(r)
T=pd.DataFrame(rows); save(T,'analysis_miss_cause_by_layer_forward.csv'); print(T.to_string())
print(FBf.cause.value_counts().to_string())

# 実際の1〜3着馬がBOXに入っていた割合（前向き）
Hs2=H.copy()
rk={}
for rid,gg in Hs2.groupby('rid'):
    gg=gg.sort_values(['score','umaban'],ascending=[False,True])
    for p,(u) in enumerate(gg.umaban.values): rk[(rid,int(u))]=p+1
bm=dict(zip(RD.rid,RD.box)); lay=dict(zip(RD.rid,RD.layer)); dt=dict(zip(RD.rid,RD.date))
rows=[]
for per,cond in [('前向き2024-2026',RD.date>='2024-01-01'),('全期間',RD.date>='2023')]:
    ids=set(RD.rid[cond])
    for L in ['≤3歳','≥4歳平場','重賞','全体']:
        for f in [1,2,3]:
            x=Hs2[(Hs2.finish==f)&(Hs2.rid.isin(ids))]
            if L!='全体': x=x[x.rid.map(lay)==L]
            inb=sum(int(u) in set(int(v) for v in bm[r].split('-')) for r,u in zip(x.rid,x.umaban))
            ranks=[rk[(r,int(u))] for r,u in zip(x.rid,x.umaban)]
            r47=sum(4<=q<=7 for q in ranks)
            rows.append(dict(period=per,layer=L,finish=f,horses=len(x),in_box=inb,in_box_rate=round(inb/len(x)*100,2),
                             model_rank_4to7=r47,model_rank_4to7_rate=round(r47/len(x)*100,2),model_rank_8plus=sum(q>=8 for q in ranks)))
T=pd.DataFrame(rows); save(T,'analysis_finish_position_in_box.csv'); print(T.to_string())

# 区分別（≥4歳平場）
RD['field_band']=pd.cut(RD.field,[0,8,9,10,20],labels=['≤8頭','9頭','10頭','11頭以上']).astype(str)
qs=RD[(RD.layer=='≥4歳平場')].sled_spread.quantile([.25,.5,.75]).values
RD['sled_spread_band']=pd.cut(RD.sled_spread,[-1,qs[0],qs[1],qs[2],1e9],labels=[f'≤{qs[0]:.0f}kg',f'{qs[0]:.0f}-{qs[1]:.0f}kg',f'{qs[1]:.0f}-{qs[2]:.0f}kg',f'>{qs[2]:.0f}kg']).astype(str)
print('sled spread quartiles (age4 flat)',qs, 'missing', RD.sled_spread.isna().sum())
rows=[]
for per in ['2023','前向き2024-2026']:
    dd=RD[(RD.period==per)&(RD.layer=='≥4歳平場')]
    for dim in ['klass','field_band','band_prerace','sled_spread_band']:
        for v,x in dd.groupby(dim):
            rows.append(dict(period=per,layer='≥4歳平場',dim=dim,value=v,**metrics(x)))
    # 比較用 ≤3歳 の水分帯
    dd=RD[(RD.period==per)&(RD.layer=='≤3歳')]
    for v,x in dd.groupby('band_prerace'):
        rows.append(dict(period=per,layer='≤3歳',dim='band_prerace',value=v,**metrics(x)))
T=pd.DataFrame(rows); save(T,'analysis_age4flat_slices.csv'); print(T.to_string())
print(RD[RD.layer=='≥4歳平場'].klass.value_counts().to_string())
RD.drop(columns=['pays_l','top3_l']).to_csv(f'{OUT}/analysis_race_table.csv',index=False,encoding='utf-8-sig') if not os.path.exists(f'{OUT}/analysis_race_table.csv') else None
