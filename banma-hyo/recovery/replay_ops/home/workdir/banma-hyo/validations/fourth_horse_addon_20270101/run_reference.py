#!/usr/bin/env python3
"""4頭目追加の買い方試算。保存済みの着順・払戻・発走前特徴の再集計のみ。学習・再推論なし。"""
import pandas as pd, numpy as np, json, itertools, sys
SRC='/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/'
OUT='/home/workdir/banma-hyo/validations/fourth_horse_addon_20270101/'
rng=np.random.default_rng(20270101)

race=pd.read_csv(SRC+'race_dataset.csv')
race['pays_l']=race.pays.map(json.loads)
h=pd.read_pickle(SRC+'horse_dataset_rr.pkl')

box=h[h.in_box==1]
boxsets=box.groupby('rid').umaban.apply(lambda s: frozenset(int(x) for x in s)).to_dict()
placed=h[h.top3==1].groupby('rid').umaban.apply(lambda s: set(int(x) for x in s)).to_dict()

def payout(bs, pays):
    return float(sum(float(p) for combo,p in pays if set(int(x) for x in combo)<=bs))

# baseline reproduction
b3=[]; 
for r in race.itertuples():
    bs=boxsets[r.rid]
    pay=payout(bs, r.pays_l)
    b3.append((int(pay>0), pay, int(len(bs & placed.get(r.rid,set()))==0)))
race['hit3']=[x[0] for x in b3]; race['pay3']=[x[1] for x in b3]; race['zero3']=[x[2] for x in b3]
print('baseline hits', race.hit3.sum(), 'pay', race.pay3.sum(), 'roi', round(race.pay3.sum()/(600*len(race))*100,2), 'zero', race.zero3.sum())
print('stored hit agree', (race.hit3==race.hit).mean(), 'stored pay agree', np.isclose(race.pay3, race.pay).mean())

# 4th horse candidates
out=h[h.in_box==0].copy()
first_out=out.sort_values(['rid','model_rank']).groupby('rid').head(1).set_index('rid')
fourth=first_out.umaban.astype(int).to_dict(); fourth_rank=first_out.model_rank.astype(int).to_dict()
o47=out[out.model_rank.between(4,7)]
def type_pick(mask):
    c=o47[mask(o47).fillna(False).astype(bool)].sort_values(['rid','model_rank']).groupby('rid').head(1)
    return c.set_index('rid').umaban.astype(int).to_dict(), c.set_index('rid').model_rank.astype(int).to_dict()
tp={}
tp['prevtime12']=type_pick(lambda d: d.pt_prev_time_rr<=2)
tp['prevtime13']=type_pick(lambda d: d.pt_prev_time_rr<=3)
tp['ti12']=type_pick(lambda d: d.ti_last1_rr<=2)
tp['ti13']=type_pick(lambda d: d.ti_last1_rr<=3)
# 4th-choice-only type: the first outside horse itself satisfies the type
fo=first_out
tp['fourth_prevtime12']=({k:int(v) for k,v in fo[fo.pt_prev_time_rr<=2].umaban.items()}, {k:int(v) for k,v in fo[fo.pt_prev_time_rr<=2].model_rank.items()})
tp['fourth_ti12']=({k:int(v) for k,v in fo[fo.ti_last1_rr<=2].umaban.items()}, {k:int(v) for k,v in fo[fo.ti_last1_rr<=2].model_rank.items()})

# gaps
p=h.pivot_table(index='rid',columns='model_rank',values='score')
sd=h.groupby('rid').score.std()
race['g34_rel']=race.rid.map((p[3]-p[4])/sd)
race['g13_rel']=race.rid.map((p[1]-p[3])/sd)

# 4-horse outcome for every possible added horse: compute per race for each distinct added horse
def four(rid, u, pays):
    bs=boxsets[rid]|{int(u)}
    pay=payout(bs,pays)
    return int(pay>0), pay, int(len(bs & placed.get(rid,set()))==0)

pays_map=dict(zip(race.rid, race.pays_l))
cache={}
def four_cached(rid,u):
    k=(rid,int(u))
    if k not in cache: cache[k]=four(rid,u,pays_map[rid])
    return cache[k]

# outcome if adding the plain 4th choice, for all races
f4=[four_cached(r, fourth[r]) for r in race.rid]
race['hit4_plain']=[x[0] for x in f4]; race['pay4_plain']=[x[1] for x in f4]; race['zero4_plain']=[x[2] for x in f4]
race['fourth_umaban']=race.rid.map(fourth); race['fourth_rank']=race.rid.map(fourth_rank)

LAYERS=['≤3歳','≥4歳平場','重賞']
BANDS=['乾<1.8','雨1.8-2.9','重≥3.0']

def build_conditions(train_mask):
    """Return dict name -> (added mask Series, added horse dict or None meaning plain fourth, prerace_ok, desc).
    Gap thresholds are quantiles of the training races only."""
    tr=race[train_mask]
    conds={}
    allmask=pd.Series(True,index=race.index)
    def add(name, mask, pick=None, prerace=True, desc=''):
        conds[name]=dict(mask=mask.fillna(False).astype(bool), pick=pick, prerace=prerace, desc=desc)
    add('C00_何も足さない', pd.Series(False,index=race.index), None, True, '常に3頭BOX')
    add('C01_全レース4位を足す', allmask, None, True, '全レースでBOX外最上位を足す')
    for key,label in [('prevtime12','前走走破タイムレース内1-2位'),('prevtime13','前走走破タイムレース内1-3位'),
                      ('ti12','水分補正タイム指数前走1-2位'),('ti13','水分補正タイム指数前走1-3位'),
                      ('fourth_prevtime12','BOX外最上位が前走走破タイム1-2位'),('fourth_ti12','BOX外最上位が水分補正タイム指数1-2位')]:
        m=race.rid.isin(tp[key][0].keys())
        add(f'T_{key}', m, key, True, f'4〜7位に{label}の馬がいるレース' if not key.startswith('fourth') else label)
    for q in [0.20,0.33,0.50]:
        thr=tr.g34_rel.quantile(q)
        add(f'G34_q{int(q*100)}', race.g34_rel<=thr, None, True, f'3位と4位のスコア差(レース内std比)が前期間の{int(q*100)}%点以下 (閾値{thr:.4f})')
    for q in [0.20,0.33,0.50]:
        thr=tr.g13_rel.quantile(q)
        add(f'CONF_g13_q{int(q*100)}', race.g13_rel<=thr, None, True, f'自信度代理: 1位と3位のスコア差(レース内std比)が前期間の{int(q*100)}%点以下 (閾値{thr:.4f})')
    # layer / prerace band / official band combos
    bases=['C01_全レース4位を足す','T_prevtime12','T_prevtime13','T_ti12','T_ti13','G34_q33','CONF_g13_q33']
    for b in bases:
        for L in LAYERS:
            add(f'{b}&層={L}', conds[b]['mask'] & (race.layer==L), conds[b]['pick'], True, conds[b]['desc']+f' かつ {L}')
        for bd in BANDS:
            add(f'{b}&発走前水分={bd}', conds[b]['mask'] & (race.band_prerace==bd), conds[b]['pick'], True, conds[b]['desc']+f' かつ 発走前水分 {bd}')
        for L in LAYERS:
            for bd in BANDS:
                add(f'{b}&層={L}&発走前水分={bd}', conds[b]['mask'] & (race.layer==L) & (race.band_prerace==bd), conds[b]['pick'], True, conds[b]['desc']+f' かつ {L} かつ 発走前水分 {bd}')
        for bd in BANDS:
            add(f'{b}&公式当日水分={bd}', conds[b]['mask'] & (race.band_official==bd), conds[b]['pick'], False, conds[b]['desc']+f' かつ 公式当日水分 {bd}（診断用）')
        for L in LAYERS:
            add(f'{b}&層={L}&公式当日水分={bd}', conds[b]['mask'] & (race.layer==L) & (race.band_official==bd), conds[b]['pick'], False, '診断用')
    return conds

def apply(cond):
    """Return arrays hit, pay, zero, added, inv for the strategy."""
    n=len(race)
    added=cond['mask'].values.copy()
    hit=race.hit3.values.astype(float).copy(); pay=race.pay3.values.astype(float).copy(); zero=race.zero3.values.astype(float).copy()
    addu=np.full(n,np.nan)
    if cond['pick'] is None:
        hh=race.hit4_plain.values; pp=race.pay4_plain.values; zz=race.zero4_plain.values
        hit[added]=hh[added]; pay[added]=pp[added]; zero[added]=zz[added]
        addu[added]=race.fourth_umaban.values[added]
    else:
        um,rk=tp[cond['pick']]
        for i,rid in enumerate(race.rid.values):
            if added[i]:
                u=um[rid]; a,b_,c=four_cached(rid,u)
                hit[i]=a; pay[i]=b_; zero[i]=c; addu[i]=u
    inv=np.where(added,2400.0,600.0)
    return dict(added=added, hit=hit, pay=pay, zero=zero, inv=inv, addu=addu)

def summarize(res, scope_mask):
    m=scope_mask
    a=res['added']&m
    n=int(m.sum()); na=int(a.sum())
    hits=int(res['hit'][m].sum()); pay=float(res['pay'][m].sum()); inv=float(res['inv'][m].sum())
    base_hits=int(race.hit3.values[m].sum()); base_pay=float(race.pay3.values[m].sum())
    dpay=float((res['pay'][a]-race.pay3.values[a]).sum()); extra=1800.0*na
    return dict(races=n, added=na,
        hits=hits, hit_rate=round(hits/n*100,2) if n else np.nan, invest=inv, payout=pay, roi=round(pay/inv*100,2) if inv else np.nan, zero=int(res['zero'][m].sum()),
        base_hits=base_hits, base_hit_rate=round(base_hits/n*100,2) if n else np.nan, base_roi=round(base_pay/(600*n)*100,2) if n else np.nan, base_zero=int(race.zero3.values[m].sum()),
        d_hits=hits-base_hits, d_roi=round(pay/inv*100-base_pay/(600*n)*100,2) if inv else np.nan, d_zero=int(res['zero'][m].sum())-int(race.zero3.values[m].sum()),
        added_hits=int(res['hit'][a].sum()), added_hit_rate=round(res['hit'][a].mean()*100,2) if na else np.nan,
        added_base_hits=int(race.hit3.values[a].sum()), added_base_hit_rate=round(race.hit3.values[a].mean()*100,2) if na else np.nan,
        added_invest=2400.0*na, added_payout=float(res['pay'][a].sum()), added_roi=round(res['pay'][a].sum()/(2400*na)*100,2) if na else np.nan,
        added_base_roi=round(race.pay3.values[a].sum()/(600*na)*100,2) if na else np.nan,
        added_zero=int(res['zero'][a].sum()), added_base_zero=int(race.zero3.values[a].sum()),
        extra_invest=extra, extra_payout=dpay, extra_roi=round(dpay/extra*100,2) if na else np.nan)

ALL=pd.Series(True,index=race.index).values
results={}
# ---------- reference: full-period conditions (thresholds from full period quantiles) ----------
conds_full=build_conditions(ALL)
rows=[]; slices=[]
for name,c in conds_full.items():
    res=apply(c); results[name]=res
    s=summarize(res,ALL); s.update(cond=name, prerace=c['prerace'], desc=c['desc']); rows.append(s)
    for scope,col,vals in [('層','layer',LAYERS),('年','year',[2023,2024,2025,2026]),('水分帯_発走前','band_prerace',BANDS+['不明']),('水分帯_公式当日','band_official',BANDS+['不明']),('半期','half',sorted(race.half.unique()))]:
        for v in vals:
            m=(race[col]==v).values
            if m.sum()==0: continue
            t=summarize(res,m); t.update(cond=name, scope=scope, group=str(v), prerace=c['prerace']); slices.append(t)
    for L in LAYERS:
        for bd in BANDS:
            for col,scope in [('band_prerace','層×水分帯_発走前'),('band_official','層×水分帯_公式当日')]:
                m=((race.layer==L)&(race[col]==bd)).values
                if m.sum()==0: continue
                t=summarize(res,m); t.update(cond=name, scope=scope, group=f'{L}|{bd}', prerace=c['prerace']); slices.append(t)
M=pd.DataFrame(rows); M.to_csv(OUT+'candidate_metrics_full.csv',index=False)
S=pd.DataFrame(slices); S.to_csv(OUT+'candidate_metrics_by_slice.csv',index=False)
pd.set_option('display.width',260); pd.set_option('display.max_rows',500)
cols=['cond','added','hits','hit_rate','roi','zero','d_hits','d_roi','d_zero','added_hits','added_base_hits','extra_payout','extra_roi']
print(M[M.prerace].sort_values('extra_roi',ascending=False)[cols].head(40).to_string(index=False))
print('--- official (diagnostic) ---')
print(M[~M.prerace].sort_values('extra_roi',ascending=False)[cols].head(15).to_string(index=False))
print('n conds', len(M), 'prerace', int(M.prerace.sum()))

# race-level for key conditions saved later
import pickle
pickle.dump(dict(results=results, conds={k:{kk:vv for kk,vv in v.items() if kk!='mask'} | {'mask':v['mask'].values} for k,v in conds_full.items()}), open(OUT+'_ref_results.pkl','wb'))
race.drop(columns=['pays_l']).to_csv(OUT+'race_base_outcomes.csv',index=False)
