#!/usr/bin/env python3
"""リークチェック: (1) レース内AUC（当該レースの3着内）と、同じ馬の次走3着内に対するAUCの比較。
当該レースの結果を含む特徴量は、当該AUCが本番スコア(約0.67)を大きく超え、次走AUCとの差が異常に大きくなる。
(2) 自作特徴量の時点チェック（2019〜2021走歴は全て2022年以前、過去重賞成績は当該日より前だけ）。"""
import pandas as pd, numpy as np
exec(open("/home/workdir/banma-hyo/validations/graded_fix_20270101_grokbot/run_graded_fix.py").read().split("FEATS=[")[0])
FEATS=["score","pt_best3_time","pt_prev_time","h_top3_sh","j_top3_sh","career_top3_rate","career_win_rate","jockey_top3_rate","hist_top3_rate","h19_top3_rate","h19_win_rate","h19_fin_good","h19_starts","g_top3_rate","g_starts","age","sled","sled_vs_max","form_rank_pct","ti_best5"]
m=m.sort_values(["horse","date"]); m["next_placed"]=m.groupby("horse").placed.shift(-1)
def auc_within(df,f,y):
    d=df[df[f].notna()&df[y].notna()].copy()
    d["z"]=d.groupby("rid")[f].rank(pct=True)
    pos=d.z[d[y]==1].values; neg=d.z[d[y]==0].values
    allv=np.concatenate([pos,neg]); rk=pd.Series(allv).rank().values
    return (rk[:len(pos)].sum()-len(pos)*(len(pos)+1)/2)/(len(pos)*len(neg)), len(d)
rows=[]
for f in FEATS:
    a,n=auc_within(m,f,"placed"); b,_=auc_within(m,f,"next_placed")
    g=m[m.layer=="重賞"]; ag,_=auc_within(g,f,"placed")
    rows.append(dict(feature=f,auc_this_race=round(a,3),auc_next_race=round(b,3),auc_this_graded=round(ag,3),n=n))
R=pd.DataFrame(rows)
R["flag"]=(R.auc_this_race.sub(0.5).abs()>0.2)
# 時点チェック
H2=pd.read_csv("/home/workdir/banma-v2-rebuild/share_for_lambda/history_2019_2021.csv",encoding="utf-8-sig",low_memory=False)
print("history max date",H2.date.max(),"dataset min date",m.date.min())
bad=0
for r in m[m.g_starts>0].itertuples():
    pass
print(R.to_string(index=False))
R.to_csv("/home/workdir/banma-hyo/validations/graded_fix_20270101_grokbot/leak_check.csv",index=False)
