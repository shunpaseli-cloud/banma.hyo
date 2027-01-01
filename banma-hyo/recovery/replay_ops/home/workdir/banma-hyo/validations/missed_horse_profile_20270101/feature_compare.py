#!/usr/bin/env python3
"""4〜10位（BOX外）で3着内に来た馬 vs 来なかった馬の発走前特徴の比較。順位内AUCで順位の影響を除く。"""
import pandas as pd, numpy as np
OUT='/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/'
h=pd.read_pickle(OUT+'horse_dataset.pkl')
h=h[(h.in_box==0)&h.model_rank.between(4,10)].copy()

F=[
 # name, column, direction note
 ('斤量(橇重量)','sled'),('斤量変化(前走比)','sled_diff'),('減量幅kg','red_kg'),('減量あり','red_any'),
 ('乗り替わり','jockey_change'),('騎手格上げ','jockey_upgrade'),
 ('前走着順','prev_finish'),('前々走着順','prev2_finish'),('前走タイム差','pt_prev_margin'),('近3走ベストタイム差','pt_best3_margin'),
 ('前走走破タイム','pt_prev_time'),('近3走ベスト走破タイム','pt_best3_time'),
 ('近5走着順ばらつき','last5_fs_std'),('近10走着順IQR(穴馬)','iqr10'),('近10走ムラ(穴馬switch10)','switch10'),
 ('休み明け日数','days_since'),('休み明け60日以上','layoff60'),('休み明け90日以上','layoff90'),
 ('クラス変化(+=昇級)','class_dir'),('クラス降級(穴馬)','class_drop'),('クラス昇級(穴馬)','class_up'),
 ('橇/前走馬体重','sled_per_prevbw'),('前走馬体重','prev_bw'),('前走馬体重変化','prev_bw_change'),
 ('枠','gate'),('枠/頭数','gate_rel'),
 ('調子順位(穴馬)','form_rank'),('調子順位pct(穴馬)','form_rank_pct'),
 ('水分補正タイム指数 前走(穴馬)','ti_last1'),('水分補正タイム指数 近5走平均(穴馬)','ti_mean5'),('水分補正タイム指数 近5走ベスト(穴馬)','ti_best5'),
 ('相手の強さ補正成績 近5走(穴馬)','perf_adj5'),('相手の強さ 近5走(穴馬)','opp5'),
 ('BOX3頭目との点差','gap_to_box3'),('BOX3頭目との点差(レース内SD比)','gap_to_box3_rel'),
 ('騎手3着内率','j_top3_sh'),('馬の3着内率','h_top3_sh'),('相手強度差','opp_diff'),('年齢','age'),('キャリア出走数','career_starts'),
]
def auc(x,y):
    m=x.notna()
    x=x[m]; y=y[m]
    n1=int(y.sum()); n0=len(y)-n1
    if n1==0 or n0==0: return np.nan, n1, n0
    r=x.rank()
    return (r[y==1].sum()-n1*(n1+1)/2)/(n1*n0), n1, n0
def strat_auc(d,col):
    num=0; den=0
    for rk,g in d.groupby('model_rank'):
        a,n1,n0=auc(g[col],g.top3)
        if np.isnan(a): continue
        num+=a*n1*n0; den+=n1*n0
    return num/den if den else np.nan

def compare(d,label):
    out=[]
    for name,col in F:
        d[col]=pd.to_numeric(d[col],errors='coerce')
        p=d[d.top3==1][col]; q=d[d.top3==0][col]
        a,n1,n0=auc(d[col],d.top3)
        sa=strat_auc(d,col)
        sd=np.sqrt((p.var()+q.var())/2)
        row=dict(group=label,feature=name,col=col,n_placed=int(p.notna().sum()),n_not=int(q.notna().sum()),
                 mean_placed=p.mean(),mean_not=q.mean(),diff=p.mean()-q.mean(),smd=(p.mean()-q.mean())/sd if sd>0 else np.nan,
                 auc=a,auc_within_rank=sa)
        signs=[]
        for y in [2023,2024,2025,2026]:
            sy=strat_auc(d[d.year==y],col)
            row[f'auc_wr_{y}']=sy
            if not np.isnan(sy): signs.append(np.sign(sy-0.5))
        base=np.sign(sa-0.5) if not np.isnan(sa) else 0
        row['years_same_dir']=int(sum(s==base for s in signs)); row['years_avail']=len(signs)
        out.append(row)
    return out
rows=[]
rows+=compare(h.copy(),'4-10位全体')
rows+=compare(h[h.model_rank.between(4,7)].copy(),'4-7位')
rows+=compare(h[h.model_rank.between(8,10)].copy(),'8-10位')
for rk in range(4,11):
    rows+=compare(h[h.model_rank==rk].copy(),f'{rk}位')
for L in ['≤3歳','≥4歳平場','重賞']:
    rows+=compare(h[(h.layer==L)&h.model_rank.between(4,7)].copy(),f'4-7位|{L}')
for bnd in ['乾<1.8','雨1.8-2.9','重≥3.0']:
    rows+=compare(h[(h.band_official==bnd)&h.model_rank.between(4,7)].copy(),f'4-7位|公式{bnd}')
    rows+=compare(h[(h.band_prerace==bnd)&h.model_rank.between(4,7)].copy(),f'4-7位|発走前{bnd}')
t=pd.DataFrame(rows)
t.to_csv(OUT+'feature_compare_placed_vs_not.csv',index=False)
pd.set_option('display.width',250)
for g in ['4-10位全体','4-7位','8-10位']:
    d=t[t.group==g].copy()
    d['absdev']=(d.auc_within_rank-0.5).abs()
    d=d.sort_values('absdev',ascending=False)
    print('=====',g)
    print(d[['feature','n_placed','n_not','mean_placed','mean_not','diff','smd','auc','auc_within_rank','auc_wr_2023','auc_wr_2024','auc_wr_2025','auc_wr_2026','years_same_dir']].round(3).to_string(index=False))
