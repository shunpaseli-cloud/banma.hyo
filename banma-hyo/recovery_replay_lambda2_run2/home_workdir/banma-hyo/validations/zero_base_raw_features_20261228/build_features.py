#!/usr/bin/env python3
# ゼロベース生特徴量データセット構築。現行モデルのスコア・順位・BOXは特徴量に使わない（評価ラベル用に別列で保持のみ）。
# 発走前 point-in-time 情報のみ。当日オッズ・人気・当日測定馬体重は使わない。
import json, numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
OUT=f'{V}/zero_base_raw_features_20261228'
H=pd.read_pickle(f'{V}/miss_deep_dive_20261228/_horses.pkl')
H=H[H.horse.notna()].copy()          # baseline 由来の非出走5行を除外
assert len(H)==65063, len(H)
S=pd.read_pickle(f'{V}/jockey_and_sled_affinity_20261228/_starts_features.pkl')
B=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv')

# ---- 履歴（2022年〜）----
U=json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json'))
rows=[]
for rc in U:
    hs=[h for h in rc['horses'] if h.get('starter', True)]
    n=len(hs)
    for h in hs:
        rows.append(dict(rid=rc['rid'], umaban=int(h['no']), hkey=h.get('key'), name=str(h.get('key','')).split('|')[0],
                         fin=h.get('finish'), status=h.get('status'), n=n, sled=h.get('w'), jockey=h.get('jockey'), sex=h.get('sex')))
A=pd.DataFrame(rows)
name2key=A.groupby('name').hkey.first().to_dict()
H['hkey2']=H.horse_key
m=H.hkey2.isna(); H.loc[m,'hkey2']=H.loc[m,'horse'].map(name2key).fillna(H.loc[m,'horse'])
late=H[~H.rid.isin(set(A.rid))][['rid','umaban','hkey2','finish','status','field','sled','jockey']].rename(columns={'hkey2':'hkey','finish':'fin','field':'n'})
late['sex']=np.nan
A=pd.concat([A, late], ignore_index=True).drop_duplicates(['rid','umaban'])
A['fin']=pd.to_numeric(A.fin, errors='coerce')
A.loc[~A.status.isin(['finished']) | (A.fin<1), 'fin']=np.nan   # 中止・失格は着順なし
A['fs']=1-(A.fin-1)/np.maximum(A.n-1,1)
A=A.sort_values(['hkey','rid']).reset_index(drop=True)

feat={}
for k,g in A.groupby('hkey', sort=False):
    rids=g.rid.values; fs=g.fs.values; fin=g.fin.values; sled=g.sled.values.astype(float)
    for i in range(len(g)):
        pf=fs[:i]; pf=pf[np.isfinite(pf)]
        last5=pf[-5:]
        prev25=pf[-5:-1]   # 2〜5走前
        d={}
        d['last5_n']=len(last5)
        d['last5_fs_mean']=np.mean(last5) if len(last5) else np.nan
        d['last5_fs_std']=np.std(last5) if len(last5)>=2 else np.nan
        d['prev25_fs_mean']=np.mean(prev25) if len(prev25) else np.nan
        d['career_fs_mean']=np.mean(pf) if len(pf) else np.nan
        d['career_n_hist']=len(pf)
        st=0
        for x in fin[:i][::-1]:
            if x==1: st+=1
            else: break
        d['win_streak']=st
        t3=0
        for x in fin[:i][::-1]:
            if np.isfinite(x) and x<=3: t3+=1
            else: break
        d['top3_streak']=t3
        l10=pf[-10:]
        d['win_rate_10']=np.mean([1 if abs(x-1)<1e-9 else 0 for x in l10]) if len(l10) else np.nan
        s3=sled[max(0,i-3):i]; s3=s3[np.isfinite(s3)]
        d['sled_last3_mean']=np.mean(s3) if len(s3) else np.nan
        l3=pf[-3:]
        d['form_slope']=np.polyfit(np.arange(len(l3)), l3, 1)[0] if len(l3)>=2 else np.nan
        feat[(rids[i], int(g.umaban.values[i]))]=d
F=pd.DataFrame([dict(rid=r, umaban=u, **v) for (r,u),v in feat.items()])
H=H.merge(F, on=['rid','umaban'], how='left', validate='1:1')
sx=A[['rid','umaban','sex']]
H=H.merge(sx, on=['rid','umaban'], how='left')
cols=['rid','umaban','j_win_sh','j_fin_sh','p_n','p_top3_sh','p_win_sh','p_fin_sh','p_dtop3_h','p_dtop3_j','rel_top3_sh','rel_n','abs_top3_sh','h_win_sh','h_fin_sh']
H=H.merge(S[cols], on=['rid','umaban'], how='left', validate='1:1')
print('sex missing', H.sex.isna().mean(), H.sex.value_counts(dropna=False).to_dict())
print('last5 coverage', H.last5_fs_mean.notna().mean(), 'p_n', H.p_n.notna().mean())

H['prev_fs']=1-(H.prev_fin_eff-1)/np.maximum(H.prev_field-1,1)
H['no_prev']=(H.has_prev!=1).astype(int)
H['sled_change_vs_last3']=H.sled-H.sled_last3_mean
H['umaban_rel']=H.umaban/H.field
H['sex_male']=(H.sex=='牡').astype(float); H.loc[H.sex.isna(),'sex_male']=np.nan
H['sex_gelding']=(H.sex=='セ').astype(float); H.loc[H.sex.isna(),'sex_gelding']=np.nan
H['is_le3']=(H.layer=='≤3歳').astype(int); H['is_graded']=(H.layer=='重賞').astype(int)
H['pair_n']=H.p_n
H['prev_bw_rel']=H.prev_bw-H.groupby('rid').prev_bw.transform('mean')
H['rel_sled_calc']=H.sled-H.groupby('rid').sled.transform('mean')

RAW=['prev_fs','prev_finish_ratio','last5_fs_mean','last5_fs_std','prev25_fs_mean','career_fs_mean','career_top3','career_win','past_form',
     'win_streak','top3_streak','win_rate_10','form_slope','p25_best_fin',
     'opp_diff','opp_strength','prev_opp_strength',
     'j_top3_sh','j_win_sh','prev_j_top3_sh','jockey_upgrade','jockey_change','same_prev_jockey','p_top3_sh','p_win_sh','pair_n','p_dtop3_h',
     'sled','rel_sled_calc','sled_diff','sled_change_vs_last3','prev_bw','prev_bw_rel','prev_bw_change',
     'age','career_starts','days_since','umaban','umaban_rel','field','race_no','moisture','moist_diff',
     'band_top3_cur','band_fit_diff','layer_change','no_prev','sex_male','sex_gelding','is_le3','is_graded']
g=H.groupby('rid')
for c in RAW:
    if c in ('field','race_no','moisture','is_le3','is_graded'): continue
    H[c+'__rp']=(g[c].rank(method='average')-1)/np.maximum(g[c].transform('count')-1,1)
    sd=g[c].transform('std')
    H[c+'__z']=(H[c]-g[c].transform('mean'))/sd.replace(0,np.nan)
H['n_runners']=g.umaban.transform('size')
H.to_pickle(f'{OUT}/_zb_horses.pkl')
json.dump(RAW, open(f'{OUT}/_raw_feature_list.json','w'), ensure_ascii=False)
print(H.shape)
print(H[RAW].isna().mean().round(3).to_string())
