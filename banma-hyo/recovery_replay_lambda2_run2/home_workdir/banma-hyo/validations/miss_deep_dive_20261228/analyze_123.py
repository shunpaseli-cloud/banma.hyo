#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""テーマ1〜3: 外れの全体像 / BOX上位が飛ぶレースの事前要因 / BOX外から馬券内に来る馬の類型"""
import numpy as np, pandas as pd
from scipy import stats
OUT='/home/workdir/banma-hyo/validations/miss_deep_dive_20261228'
H=pd.read_pickle(f'{OUT}/_horses.pkl'); R=pd.read_pickle(f'{OUT}/_race_features.pkl')
STAKE=600
LAYERS=['≤3歳','≥4歳平場','重賞']
PERIODS={'全体':np.ones(len(R),bool),'Train 2023–2025':R.p_train2325.values,'2025年内部検証':R.p_val2025.values,
         '2026年テスト':R.p_test2026.values,'チェック期間 2025年1月1日〜2026年11月7日':R.p_check.values}

# ================= テーマ1 =================
rows=[]
for pn,pm in PERIODS.items():
    for lay in ['3層合計']+LAYERS:
        m=pm & ((R.layer==lay).values if lay!='3層合計' else True)
        sub=R[m]; n=len(sub)
        for k in [0,1,2,3]:
            s=sub[sub.k==k]
            rows.append(dict(period=pn, layer=lay, k=f'{k}頭絡み', n_period=n, n=len(s), share=len(s)/n if n else np.nan,
                             hits=int(s.hit.sum()), mean_trifecta_pay=s.trifecta_pay.mean(),
                             mean_return_per_race=s.pay.mean(), roi=s.pay.sum()/(len(s)*STAKE)*100 if len(s) else np.nan,
                             roi_contribution_pt=s.pay.sum()/(n*STAKE)*100 if n else np.nan,
                             deadheat_n=int((s.cat=='同着例外').sum())))
        rows.append(dict(period=pn, layer=lay, k='全体', n_period=n, n=n, share=1.0, hits=int(sub.hit.sum()),
                         mean_trifecta_pay=sub.trifecta_pay.mean(), mean_return_per_race=sub.pay.mean(),
                         roi=sub.pay.sum()/(n*STAKE)*100 if n else np.nan, roi_contribution_pt=sub.pay.sum()/(n*STAKE)*100 if n else np.nan,
                         deadheat_n=int((sub.cat=='同着例外').sum())))
T1=pd.DataFrame(rows); T1.to_csv(f'{OUT}/t1_involvement_breakdown.csv', index=False, encoding='utf-8-sig')
# 年別
rows=[]
for y in [2023,2024,2025,2026]:
    sub=R[R.year==y]; n=len(sub)
    rows.append(dict(year=y, n=n, **{f'k{k}':int((sub.k==k).sum()) for k in range(4)}, **{f'k{k}_share':float((sub.k==k).mean()) for k in range(4)}, hits=int(sub.hit.sum()), hit_rate=float(sub.hit.mean()), roi=sub.pay.sum()/(n*STAKE)*100))
pd.DataFrame(rows).to_csv(f'{OUT}/t1_by_year.csv', index=False, encoding='utf-8-sig')

# ================= テーマ2 =================
FEATS={
 'gap12_sd':'スコア差 1位−2位 (SD)', 'gap13_sd':'スコア差 1位−3位 (SD)', 'gap23_sd':'スコア差 2位−3位 (SD)',
 'gap34_sd':'スコア差 3位−4位 (SD)', 'gap35_sd':'スコア差 3位−5位 (SD)', 'top3_vs_rest_sd':'上位3頭平均−残り平均 (SD)',
 'entropy':'スコア分布エントロピー（正規化）', 'top3_mass':'上位3頭のソフトマックス占有率', 'box_mean_score_z':'BOX平均スコア (SD)', 'sd':'レース内スコアSD',
 'box_sled_up_mean':'BOX平均 斤量変化（前走比）', 'box_sled_up_max':'BOX最大 斤量変化（前走比）', 'box_sled_up30_n':'BOX内 斤量+30kg以上の頭数',
 'box_days_mean':'BOX平均 前走間隔（日）', 'box_days_max':'BOX最大 前走間隔（日）', 'box_layoff60_n':'BOX内 休み明け60日以上の頭数', 'box_short7_n':'BOX内 連戦7日以内の頭数',
 'box_noprev_n':'BOX内 前走なし（初出走等）頭数', 'box_thin_n':'BOX内 過去3走以下の頭数', 'box_career_min':'BOX最小 過去出走数', 'box_career_mean':'BOX平均 過去出走数',
 'box_prevwin_n':'BOX内 前走1着の頭数', 'box_prevtop3_n':'BOX内 前走3着内の頭数', 'box_prevbad_n':'BOX内 前走大敗の頭数',
 'box_age_mean':'BOX平均 年齢', 'box_pf_mean':'BOX平均 past_form', 'box_pf_min':'BOX最小 past_form', 'axis_pf':'軸（1位）past_form',
 'box_jockey_change_n':'BOX内 乗り替わり頭数', 'box_opp_harder_mean':'BOX平均 相手強化度（今回−前走）',
 'field':'頭数', 'moisture':'馬場水分', 'moist_absdiff_race':'馬場水分変化（前走比, レース平均）', 'moist_jump_intraday':'同日直前レースとの水分差', 'moist_jump_prevday':'前日平均との水分差',
 'month':'月', 'race_no':'レース番号', 'race_noprev_share':'レース内 前走なし比率', 'race_thin_share':'レース内 過去3走以下比率', 'race_prevbad_share':'レース内 前走大敗比率',
 'race_career_mean':'レース平均 過去出走数', 'race_age_mean':'レース平均 年齢', 'out_prevbad_n':'BOX外の前走大敗馬の頭数',
}
def auc_p(x, y):
    ok=np.isfinite(x); x=x[ok]; y=y[ok]
    n1=int(y.sum()); n0=len(y)-n1
    if n1<5 or n0<5 or len(np.unique(x))<2: return np.nan, np.nan, n1, n0, np.nan
    u,p=stats.mannwhitneyu(x[y==1], x[y==0], alternative='two-sided')
    auc=u/(n1*n0)
    # Cohen's d
    s=np.sqrt(((n1-1)*np.var(x[y==1],ddof=1)+(n0-1)*np.var(x[y==0],ddof=1))/max(n1+n0-2,1))
    d=(np.mean(x[y==1])-np.mean(x[y==0]))/s if s>0 else np.nan
    return auc, p, n1, n0, d
COMPS={'0頭絡み vs それ以外':(lambda d:(d.k==0).values, lambda d:np.ones(len(d),bool)),
       '0〜1頭絡み vs 2〜3頭絡み':(lambda d:(d.k<=1).values, lambda d:np.ones(len(d),bool)),
       '0頭絡み vs 1頭絡み':(lambda d:(d.k==0).values, lambda d:(d.k<=1).values)}
SPL={'train':'p_train2325','test2026':'p_test2026'}
rows=[]
for cn,(yf,subf) in COMPS.items():
  for lay in ['3層合計']+LAYERS:
    res={}
    for sn,sc in SPL.items():
        d=R[R[sc].values & subf(R) & ((R.layer==lay).values if lay!='3層合計' else True)]
        y=yf(d).astype(int)
        for f,lab in FEATS.items():
            auc,p,n1,n0,dd=auc_p(d[f].values.astype(float), y)
            res[(sn,f)]=(auc,p,n1,n0,dd, float(np.nanmean(d[f].values[y==1])) if (y==1).any() else np.nan, float(np.nanmean(d[f].values[y==0])) if (y==0).any() else np.nan)
    for f,lab in FEATS.items():
        a=res[('train',f)]; b=res[('test2026',f)]
        rep=bool(np.isfinite(a[0]) and np.isfinite(b[0]) and a[1]<0.05 and b[1]<0.05 and np.sign(a[0]-0.5)==np.sign(b[0]-0.5))
        rows.append(dict(comparison=cn, layer=lay, feature=f, label=lab,
            train_auc=a[0], train_p=a[1], train_n_pos=a[2], train_n_neg=a[3], train_d=a[4], train_mean_pos=a[5], train_mean_neg=a[6],
            test_auc=b[0], test_p=b[1], test_n_pos=b[2], test_n_neg=b[3], test_d=b[4], test_mean_pos=b[5], test_mean_neg=b[6], replicated=rep))
T2=pd.DataFrame(rows); T2.to_csv(f'{OUT}/t2_race_factors_train_test.csv', index=False, encoding='utf-8-sig')

# 飛んだBOX馬（BOX内で馬券外）の馬単位要因: 0頭絡み・1頭絡みレース内
Rk=R.set_index('rid').k
H['k']=H.rid.map(Rk)
H['train']=H.year<=2025
BOXF={
 'sled_diff':'斤量変化（前走比）','days_since':'前走間隔（日）','career_starts':'過去出走数','prev_finish':'前走着順','age':'年齢',
 'past_form':'past_form','opp_diff':'相手強化度（今回−前走）','jockey_upgrade':'騎手強化度','moist_absdiff':'馬場水分変化（前走比）',
 'sled':'斤量','score':'モデルスコア','p25_mean_fin':'2〜5走前平均着順','j_top3_sh':'騎手3着内率','h_top3_sh':'馬の通算3着内率',
}
rows=[]
# 比較A: BOX馬のうち馬券外 vs 馬券内（全レース） / 比較B: 0頭絡みレースのBOX馬 vs 2〜3頭絡みレースのBOX馬
for cn, sel, yfun in [('BOX馬 馬券外 vs 馬券内（全レース）', lambda d: d.in_box, lambda d: (d.placed==0).values),
                      ('0頭絡みレースのBOX馬 vs 2〜3頭絡みレースのBOX馬', lambda d: d.in_box & ((d.k==0)|(d.k>=2)), lambda d: (d.k==0).values),
                      ('0〜1頭絡みレースのBOX馬 vs 2〜3頭絡みレースのBOX馬', lambda d: d.in_box, lambda d: (d.k<=1).values)]:
  for lay in ['3層合計']+LAYERS:
    res={}
    for sn, tm in [('train', True), ('test2026', False)]:
        d=H[sel(H) & ((H.train==tm)) & ((H.layer==lay) if lay!='3層合計' else True)]
        y=yfun(d).astype(int)
        for f,lab in BOXF.items():
            res[(sn,f)]=auc_p(d[f].values.astype(float), y)+(float(np.nanmean(d[f].values[y==1])), float(np.nanmean(d[f].values[y==0])))
    for f,lab in BOXF.items():
        a=res[('train',f)]; b=res[('test2026',f)]
        rep=bool(np.isfinite(a[0]) and np.isfinite(b[0]) and a[1]<0.05 and b[1]<0.05 and np.sign(a[0]-0.5)==np.sign(b[0]-0.5))
        rows.append(dict(comparison=cn, layer=lay, feature=f, label=lab, train_auc=a[0], train_p=a[1], train_n_pos=a[2], train_n_neg=a[3], train_d=a[4], train_mean_pos=a[5], train_mean_neg=a[6],
                         test_auc=b[0], test_p=b[1], test_n_pos=b[2], test_n_neg=b[3], test_d=b[4], test_mean_pos=b[5], test_mean_neg=b[6], replicated=rep))
T2h=pd.DataFrame(rows); T2h.to_csv(f'{OUT}/t2_box_horse_factors_train_test.csv', index=False, encoding='utf-8-sig')

# 飛んだBOX馬の着順分布（どこまで沈んだか）
bx=H[H.in_box].copy()
bx['fin_eff']=np.where(bx.finish.isna(), bx.field+1, bx.finish)
rows=[]
for k in range(4):
    s=bx[(bx.k==k)&(bx.placed==0)]
    rows.append(dict(k=k, failed_box_horses=len(s), fin4=float((s.fin_eff==4).mean()), fin5=float((s.fin_eff==5).mean()), fin6plus=float((s.fin_eff>=6).mean()),
                     mean_rank=float(s['rank'].mean()), prevbad_share=float((s.prev_bad==1).mean())))
pd.DataFrame(rows).to_csv(f'{OUT}/t2_failed_box_finish_dist.csv', index=False, encoding='utf-8-sig')
# 飛んだBOX馬のモデル順位別
rows=[]
for k in range(4):
    for rk in [1,2,3]:
        s=bx[(bx.k==k)&(bx['rank']==rk)]
        rows.append(dict(k=k, rank=rk, n=len(s), fail_rate=float((s.placed==0).mean())))
pd.DataFrame(rows).to_csv(f'{OUT}/t2_box_rank_fail_rate.csv', index=False, encoding='utf-8-sig')

# ================= テーマ3 =================
I=H[(~H.in_box)&(H.placed==1)].copy()
I['debut']=I.has_prev!=1
I['prevbad']=(I.prev_bad==1)
I['prevgood']=(I.has_prev==1)&(I.prev_bad!=1)
I['long_layoff']=(I.days_since>=60)
I['thin']=(I.career_starts<=3)
# 排他分類（優先順）: A 前走大敗 / C 初出走・データ薄・長期休み明け / B 前走好走（残り）
I['type']=np.where(I.prevbad, 'A 前走大敗巻き返し', np.where(I.debut | I.thin | I.long_layoff, 'C 初出走・データ薄・長期休み明け', 'B 前走好走(1〜5着)なのにBOX外'))
# D 条件フラグ（重複可）
I['D_sled_down30']=I.sled_diff<=-30
I['D_opp_weaker']=I.opp_diff<=-0.02
I['D_jockey_upgrade']=I.jockey_upgrade>=0.03
I['D_moist_change']=I.moist_absdiff>=1.0
I['D_any']=I[['D_sled_down30','D_opp_weaker','D_jockey_upgrade','D_moist_change']].any(axis=1)
I['rank_band']=np.where(I['rank']<=6, I['rank'].astype(int).astype(str)+'位', '7位以下')
I.to_pickle(f'{OUT}/_intruders.pkl')
print('intruders', len(I), I.type.value_counts().to_dict())

rows=[]
for pn, pm in [('全体', None), ('train', 'p_train2325'), ('test2026', 'p_test2026')]:
    rids = set(R.rid) if pm is None else set(R[R[pm]].rid)
    for lay in ['3層合計']+LAYERS:
        for k in [0,1,2,3,'all']:
            s=I[I.rid.isin(rids) & ((I.layer==lay) if lay!='3層合計' else True) & ((I.k==k) if k!='all' else True)]
            races_k = R[R.rid.isin(rids) & ((R.layer==lay) if lay!='3層合計' else True) & ((R.k==k) if k!='all' else True)]
            for t in ['A 前走大敗巻き返し','B 前走好走(1〜5着)なのにBOX外','C 初出走・データ薄・長期休み明け']:
                st=s[s.type==t]
                rows.append(dict(period=pn, layer=lay, k=('全体' if k=='all' else f'{k}頭絡み'), type=t, n_intruders=len(s), n=len(st), share=len(st)/len(s) if len(s) else np.nan,
                                 races=len(races_k), per_race=len(st)/len(races_k) if len(races_k) else np.nan,
                                 D_any_share=float(st.D_any.mean()) if len(st) else np.nan,
                                 mean_rank=float(st['rank'].mean()) if len(st) else np.nan,
                                 share_rank_ge7=float((st['rank']>=7).mean()) if len(st) else np.nan))
T3=pd.DataFrame(rows); T3.to_csv(f'{OUT}/t3_intruder_types.csv', index=False, encoding='utf-8-sig')

# レース単位: 各絡み区分で「どの類型が入り込んだか」（レースに1頭以上）
rows=[]
for k in [0,1,2]:
    rk=R[R.k==k]
    s=I[I.k==k]
    d=dict(k=f'{k}頭絡み', races=len(rk), intruders=len(s))
    for t,code in [('A 前走大敗巻き返し','A'),('B 前走好走(1〜5着)なのにBOX外','B'),('C 初出走・データ薄・長期休み明け','C')]:
        rr=set(s[s.type==t].rid); d[f'races_with_{code}']=len(rr); d[f'share_races_with_{code}']=len(rr)/len(rk)
    rr=set(s[s.D_any].rid); d['races_with_Dany']=len(rr); d['share_races_with_Dany']=len(rr)/len(rk)
    # 0頭絡み: 3頭すべてがどの類型か（組合せ）
    if k==0:
        combo=s.groupby('rid').type.apply(lambda x: ''.join(sorted(t[0] for t in x)))
        d['combos']=combo.value_counts().to_dict()
    rows.append(d)
T3r=pd.DataFrame(rows); T3r.to_csv(f'{OUT}/t3_race_type_presence.csv', index=False, encoding='utf-8-sig')
print(T3r.to_string())

# D フラグの基準率比較: 類型別 intruder vs 同じ類型の BOX外で馬券外だった馬
O=H[(~H.in_box)&(H.placed==0)].copy()
O['debut']=O.has_prev!=1; O['prevbad']=(O.prev_bad==1); O['long_layoff']=(O.days_since>=60); O['thin']=(O.career_starts<=3)
O['type']=np.where(O.prevbad, 'A 前走大敗巻き返し', np.where(O.debut | O.thin | O.long_layoff, 'C 初出走・データ薄・長期休み明け', 'B 前走好走(1〜5着)なのにBOX外'))
for c,f in [('D_sled_down30', lambda d: d.sled_diff<=-30),('D_opp_weaker', lambda d: d.opp_diff<=-0.02),('D_jockey_upgrade', lambda d: d.jockey_upgrade>=0.03),('D_moist_change', lambda d: d.moist_absdiff>=1.0)]:
    O[c]=f(O)
O['D_any']=O[['D_sled_down30','D_opp_weaker','D_jockey_upgrade','D_moist_change']].any(axis=1)
rows=[]
for t in ['A 前走大敗巻き返し','B 前走好走(1〜5着)なのにBOX外','C 初出走・データ薄・長期休み明け','全体']:
    for sn, tm in [('train',True),('test2026',False),('全体',None)]:
        si=I[(I.type==t) if t!='全体' else np.ones(len(I),bool)]; so=O[(O.type==t) if t!='全体' else np.ones(len(O),bool)]
        if tm is not None: si=si[si.train==tm]; so=so[so.train==tm]
        for c in ['D_sled_down30','D_opp_weaker','D_jockey_upgrade','D_moist_change','D_any']:
            a=int(si[c].sum()); b=len(si)-a; cc=int(so[c].sum()); dd=len(so)-cc
            p=stats.fisher_exact([[a,b],[cc,dd]])[1] if len(si) and len(so) else np.nan
            rows.append(dict(type=t, split=sn, flag=c, intruder_n=len(si), intruder_rate=a/len(si) if len(si) else np.nan,
                             out_unplaced_n=len(so), out_unplaced_rate=cc/len(so) if len(so) else np.nan, fisher_p=p))
pd.DataFrame(rows).to_csv(f'{OUT}/t3_D_flags_vs_base.csv', index=False, encoding='utf-8-sig')

# 順位分布
rows=[]
for t in ['A 前走大敗巻き返し','B 前走好走(1〜5着)なのにBOX外','C 初出走・データ薄・長期休み明け']:
    for k in [0,1,2]:
        s=I[(I.type==t)&(I.k==k)]
        rows.append(dict(type=t, k=k, n=len(s), **{f'rank{r}':int((s['rank']==r).sum()) for r in [4,5,6]}, rank_ge7=int((s['rank']>=7).sum())))
pd.DataFrame(rows).to_csv(f'{OUT}/t3_intruder_rank_dist.csv', index=False, encoding='utf-8-sig')
print('done')
