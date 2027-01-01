#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""テーマ4: 見送りゲート（買い目は変えず、事前特徴量で外れやすいレースを見送る）の厳密OOS検証。
2023〜2024年で候補生成 → 2025年内部検証で選抜 → 2026年テストで検証。発走前情報のみ。"""
import numpy as np, pandas as pd, itertools, json
OUT='/home/workdir/banma-hyo/validations/miss_deep_dive_20261228'
R=pd.read_pickle(f'{OUT}/_race_features.pkl').reset_index(drop=True)
STAKE=600
R['moist_missing']=R.moisture.isna().astype(int)
FEATS={'sd':'レース内スコアSD','gap12_sd':'1位−2位差','gap13_sd':'1位−3位差','gap34_sd':'3位−4位差','gap35_sd':'3位−5位差',
 'top3_vs_rest_sd':'上位3頭平均−残り平均','entropy':'エントロピー','top3_mass':'上位3頭占有率','field':'頭数','moisture':'馬場水分',
 'race_no':'レース番号','month':'月','race_age_mean':'レース平均年齢','box_age_mean':'BOX平均年齢','race_career_mean':'レース平均過去出走数',
 'box_career_mean':'BOX平均過去出走数','box_career_min':'BOX最小過去出走数','race_thin_share':'レース内 過去3走以下比率','box_thin_n':'BOX内 過去3走以下頭数',
 'box_noprev_n':'BOX内 前走なし頭数','race_noprev_share':'レース内 前走なし比率','axis_pf':'軸past_form','box_pf_mean':'BOX平均past_form','box_pf_min':'BOX最小past_form',
 'box_opp_harder_mean':'BOX平均 相手強化度','box_prevtop3_n':'BOX内 前走3着内頭数','box_prevwin_n':'BOX内 前走1着頭数','box_prevbad_n':'BOX内 前走大敗頭数',
 'race_prevbad_share':'レース内 前走大敗比率','out_prevbad_n':'BOX外 前走大敗頭数','box_sled_up_mean':'BOX平均斤量変化','box_sled_up_max':'BOX最大斤量変化',
 'box_days_mean':'BOX平均前走間隔','box_days_max':'BOX最大前走間隔','box_layoff60_n':'BOX内 休み明け60日以上','box_jockey_change_n':'BOX内 乗り替わり頭数',
 'moist_jump_intraday':'同日直前レースとの水分差','moist_jump_prevday':'前日平均との水分差','moist_absdiff_race':'前走比水分変化（レース平均）'}
L=R.p_learn2324.values; V=R.p_val2025.values
qs=[0.1,0.15,0.2,0.25,0.3,0.35,0.4,0.5,0.6,0.65,0.7,0.75,0.8,0.85,0.9]
conds=[]  # (name, keep_mask)
for f,lab in FEATS.items():
    x=R[f].values.astype(float)
    ths=np.unique(np.nanquantile(x[L], qs))
    for t in ths:
        # skip if x <= t  (NaN は見送らない=買う)
        conds.append((f, lab, '<=', float(t), ~(x<=t)))
        conds.append((f, lab, '>=', float(t), ~(x>=t)))
# 層条件
for lay in ['≤3歳','≥4歳平場','重賞']:
    conds.append(('layer','層','==',lay, ~(R.layer==lay).values))
# 本番推奨ゲート（近似）
prod=R.prod_reco.values.astype(bool)

hit=R.hit.values.astype(float); pay=R.pay.values.astype(float); k0=(R.k.values==0)
def metrics(keep, m):
    kk=keep & m; n=int(kk.sum()); N=int(m.sum())
    if n==0: return dict(n=0)
    return dict(n=n, retention=n/N, hits=int(hit[kk].sum()), hit_rate=hit[kk].sum()/n, roi=pay[kk].sum()/(n*STAKE)*100,
                zero=int(k0[kk].sum()), zero_rate=k0[kk].sum()/n,
                base_hit_rate=hit[m].sum()/N, base_roi=pay[m].sum()/(N*STAKE)*100, base_zero_rate=k0[m].sum()/N,
                hits_lost=int(hit[m & ~keep].sum()), skipped=int((m & ~keep).sum()))
allm=np.ones(len(R),bool)
rows=[]
for i,(f,lab,op,t,keep) in enumerate(conds):
    a=metrics(keep,L); b=metrics(keep,V)
    rows.append(dict(cid=i, feature=f, label=lab, op=op, thr=t, L_ret=a['retention'], L_dhit=(a['hit_rate']-a['base_hit_rate'])*100, L_droi=a['roi']-a['base_roi'],
                     L_dzero=(a['zero_rate']-a['base_zero_rate'])*100,
                     V_ret=b['retention'], V_dhit=(b['hit_rate']-b['base_hit_rate'])*100, V_droi=b['roi']-b['base_roi'], V_dzero=(b['zero_rate']-b['base_zero_rate'])*100))
S1=pd.DataFrame(rows)
MINRET=0.5
S1['L_both']=(S1.L_dhit>0)&(S1.L_droi>0)&(S1.L_ret>=MINRET)&(S1.L_ret<0.999)
S1.to_csv(f'{OUT}/t4_single_candidates_learn.csv', index=False, encoding='utf-8-sig')
print('single candidates', len(S1), 'pass learn both', int(S1.L_both.sum()))

# 2条件: 学習期間で両指標改善した単条件の上位から組合せ（AND=両方満たせば買う, OR=どちらか満たせば買う）
pool=S1[S1.L_both].copy()
pool['score']=pool.L_dhit/ max(pool.L_dhit.std(),1e-9) + pool.L_droi/max(pool.L_droi.std(),1e-9)
pool=pool.sort_values('score', ascending=False)
# 同一特徴の近接閾値を間引く
pool=pool.drop_duplicates(['feature','op']).head(40)
print('pool', len(pool))
rows2=[]
for (i1,r1),(i2,r2) in itertools.combinations(pool.iterrows(),2):
    if r1.feature==r2.feature: continue
    k1=conds[int(r1.cid)][4]; k2=conds[int(r2.cid)][4]
    for mode in ['AND','OR']:
        keep=(k1&k2) if mode=='AND' else (k1|k2)
        a=metrics(keep,L); b=metrics(keep,V)
        if a['n']==0 or b['n']==0: continue
        rows2.append(dict(c1=int(r1.cid), c2=int(r2.cid), mode=mode,
            rule=f"NOT({r1.label} {r1.op} {r1.thr if isinstance(r1.thr,str) else round(float(r1.thr),4)}) {'AND' if mode=='AND' else 'OR'} NOT({r2.label} {r2.op} {r2.thr if isinstance(r2.thr,str) else round(float(r2.thr),4)}) を購入",
            L_ret=a['retention'], L_dhit=(a['hit_rate']-a['base_hit_rate'])*100, L_droi=a['roi']-a['base_roi'], L_dzero=(a['zero_rate']-a['base_zero_rate'])*100,
            V_ret=b['retention'], V_dhit=(b['hit_rate']-b['base_hit_rate'])*100, V_droi=b['roi']-b['base_roi'], V_dzero=(b['zero_rate']-b['base_zero_rate'])*100))
S2=pd.DataFrame(rows2)
S2['L_both']=(S2.L_dhit>0)&(S2.L_droi>0)&(S2.L_ret>=MINRET)
S2.to_csv(f'{OUT}/t4_pair_candidates_learn.csv', index=False, encoding='utf-8-sig')
print('pair candidates', len(S2), 'pass learn both', int(S2.L_both.sum()))

# 選抜: 学習期間で両指標改善した候補のうち、2025内部検証で両指標改善 かつ 維持率>=0.5 のものから、
# 2025の標準化 Δ的中率 + 標準化 Δ回収率 が最大のもの。なければ 2025 の同スコア最大（両指標改善なしでも）を記録。
def select(S, name):
    c=S[S.L_both].copy()
    if len(c)==0: return None, None
    c['V_score']=c.V_dhit/max(c.V_dhit.std(),1e-9)+c.V_droi/max(c.V_droi.std(),1e-9)
    ok=c[(c.V_dhit>0)&(c.V_droi>0)&(c.V_ret>=MINRET)]
    best_any=c.sort_values('V_score', ascending=False).iloc[0]
    best_ok=ok.sort_values('V_score', ascending=False).iloc[0] if len(ok) else None
    print(name, 'learn-pass', len(c), 'val-pass', len(ok))
    return best_ok, best_any
sel1_ok, sel1_any=select(S1,'single')
sel2_ok, sel2_any=select(S2,'pair')
json.dump(dict(single_ok=None if sel1_ok is None else sel1_ok.to_dict(), single_any=None if sel1_any is None else sel1_any.to_dict(),
               pair_ok=None if sel2_ok is None else sel2_ok.to_dict(), pair_any=None if sel2_any is None else sel2_any.to_dict()),
          open(f'{OUT}/t4_selection.json','w'), ensure_ascii=False, indent=1, default=str)
for nm,s in [('single_ok',sel1_ok),('single_any',sel1_any),('pair_ok',sel2_ok),('pair_any',sel2_any)]:
    print(nm, None if s is None else s.to_dict())

# 保存: 条件マスク生成用
import pickle
pickle.dump(dict(conds=conds), open(f'{OUT}/_t4_conds.pkl','wb'))
