#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import numpy as np, pandas as pd, pickle, json
OUT='/home/workdir/banma-hyo/validations/miss_deep_dive_20261228'
R=pd.read_pickle(f'{OUT}/_race_features.pkl').reset_index(drop=True)
conds=pickle.load(open(f'{OUT}/_t4_conds.pkl','rb'))['conds']
S1=pd.read_csv(f'{OUT}/t4_single_candidates_learn.csv', encoding='utf-8-sig')
S2=pd.read_csv(f'{OUT}/t4_pair_candidates_learn.csv', encoding='utf-8-sig')
STAKE=600
hit=R.hit.values.astype(float); pay=R.pay.values.astype(float); k0=(R.k.values==0); k01=(R.k.values<=1)
G={}
G['基準 全レース購入']=np.ones(len(R),bool)
c=conds[224]; G['単一ゲート: 上位3頭占有率 > 0.6867 のみ購入']=c[4]
G['2条件ゲート: 上位3頭占有率 > 0.6583 かつ 1位−2位差 < 1.0448 のみ購入']=conds[220][4] & conds[57][4]
G['本番推奨ゲート（近似: 軸past_form≥0.65 またはメムロ出走）']=R.prod_reco.values.astype(bool)
# 参考: 維持率70%以上で2025両改善の最良単一
S1['V_score']=S1.V_dhit/S1.V_dhit.std()+S1.V_droi/S1.V_droi.std()
alt=S1[S1.L_both & (S1.V_dhit>0) & (S1.V_droi>0) & (S1.V_ret>=0.7)].sort_values('V_score', ascending=False)
print('alt>=70% count', len(alt))
if len(alt):
    a=alt.iloc[0]; print(a.to_dict())
    G[f'参考 維持率70%以上の最良単一: NOT({a.label} {a.op} {a.thr:.4f})']=conds[int(a.cid)][4]
S2['V_score']=S2.V_dhit/S2.V_dhit.std()+S2.V_droi/S2.V_droi.std()
alt2=S2[S2.L_both & (S2.V_dhit>0) & (S2.V_droi>0) & (S2.V_ret>=0.7)].sort_values('V_score', ascending=False)
print('alt2>=70% count', len(alt2))
if len(alt2):
    a=alt2.iloc[0]; print(a.to_dict())
    k=(conds[int(a.c1)][4] & conds[int(a.c2)][4]) if a['mode']=='AND' else (conds[int(a.c1)][4] | conds[int(a.c2)][4])
    G['参考 維持率70%以上の最良2条件: '+a.rule]=k
# 本番推奨 AND 単一ゲート
G['本番推奨ゲート（近似）かつ 単一ゲート']=G['本番推奨ゲート（近似: 軸past_form≥0.65 またはメムロ出走）'] & c[4]

PER={'2023〜2024年（候補生成）':R.p_learn2324.values,'2025年内部検証':R.p_val2025.values,'Train 2023–2025':R.p_train2325.values,
     '2026年テスト':R.p_test2026.values,'確認期間 2025年1月1日〜2026年11月7日':R.p_check.values,'全期間 2023–2026':np.ones(len(R),bool)}
rows=[]
for gn,keep in G.items():
    for pn,pm in PER.items():
        for lay in ['3層合計','≤3歳','≥4歳平場','重賞']:
            m=pm & ((R.layer==lay).values if lay!='3層合計' else True)
            kk=keep&m; n=int(kk.sum()); N=int(m.sum())
            if N==0: continue
            rows.append(dict(gate=gn, period=pn, layer=lay, n_all=N, n_kept=n, retention=n/N, hits=int(hit[kk].sum()),
                hit_rate=hit[kk].sum()/n*100 if n else np.nan, roi=pay[kk].sum()/(n*STAKE)*100 if n else np.nan,
                zero=int(k0[kk].sum()), zero_rate=k0[kk].sum()/n*100 if n else np.nan, k01_rate=k01[kk].sum()/n*100 if n else np.nan,
                base_hits=int(hit[m].sum()), base_hit_rate=hit[m].sum()/N*100, base_roi=pay[m].sum()/(N*STAKE)*100,
                base_zero=int(k0[m].sum()), base_zero_rate=k0[m].sum()/N*100,
                hits_skipped=int(hit[m & ~keep].sum()), skipped_roi=pay[m & ~keep].sum()/((m & ~keep).sum()*STAKE)*100 if (m & ~keep).sum() else np.nan))
E=pd.DataFrame(rows)
E['d_hit_pt']=E.hit_rate-E.base_hit_rate; E['d_roi_pt']=E.roi-E.base_roi; E['d_zero_pt']=E.zero_rate-E.base_zero_rate
E.to_csv(f'{OUT}/t4_gate_metrics_by_period_layer.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width',300); pd.set_option('display.max_rows',300); pd.set_option('display.max_colwidth',60)
print(E[E.layer=='3層合計'][['gate','period','n_all','n_kept','retention','hits','hit_rate','roi','zero','zero_rate','base_hits','base_hit_rate','base_roi','base_zero','hits_skipped','skipped_roi']].round(3).to_string())

# bootstrap
rng=np.random.default_rng(20261228)
dates=R.date.values
def boot(keep, m, B=2000):
    idx=np.where(m)[0]
    res={}
    # race-level
    dh=[]; dr=[]; dz=[]
    for b in range(B):
        s=rng.choice(idx, len(idx), replace=True)
        kk=keep[s]
        if kk.sum()==0: continue
        dh.append(hit[s][kk].mean()-hit[s].mean()); dr.append(pay[s][kk].sum()/(kk.sum()*STAKE)-pay[s].sum()/(len(s)*STAKE)); dz.append(k0[s][kk].mean()-k0[s].mean())
    res['race']=(np.percentile(dh,[2.5,97.5]), np.percentile(dr,[2.5,97.5]), np.percentile(dz,[2.5,97.5]), np.mean(np.array(dh)<=0), np.mean(np.array(dr)<=0))
    ud=np.unique(dates[idx]); groups={d: idx[dates[idx]==d] for d in ud}
    dh=[]; dr=[]; dz=[]
    for b in range(B):
        sd=rng.choice(ud, len(ud), replace=True)
        s=np.concatenate([groups[d] for d in sd]); kk=keep[s]
        if kk.sum()==0: continue
        dh.append(hit[s][kk].mean()-hit[s].mean()); dr.append(pay[s][kk].sum()/(kk.sum()*STAKE)-pay[s].sum()/(len(s)*STAKE)); dz.append(k0[s][kk].mean()-k0[s].mean())
    res['day']=(np.percentile(dh,[2.5,97.5]), np.percentile(dr,[2.5,97.5]), np.percentile(dz,[2.5,97.5]), np.mean(np.array(dh)<=0), np.mean(np.array(dr)<=0))
    return res
brows=[]
for gn,keep in G.items():
    if gn.startswith('基準'): continue
    for pn in ['2025年内部検証','2026年テスト','確認期間 2025年1月1日〜2026年11月7日','全期間 2023–2026']:
        r=boot(keep, PER[pn])
        for kind in ['race','day']:
            h_,r_,z_,ph,pr=r[kind]
            brows.append(dict(gate=gn, period=pn, bootstrap=kind, d_hit_lo=h_[0]*100, d_hit_hi=h_[1]*100, d_roi_lo=r_[0]*100, d_roi_hi=r_[1]*100,
                              d_zero_lo=z_[0]*100, d_zero_hi=z_[1]*100, p_hit_le0=ph, p_roi_le0=pr))
Bs=pd.DataFrame(brows); Bs.to_csv(f'{OUT}/t4_gate_bootstrap.csv', index=False, encoding='utf-8-sig')
print(Bs.round(3).to_string())
pickle.dump(G, open(f'{OUT}/_t4_gates.pkl','wb'))
