import pandas as pd, numpy as np
from scipy import stats
pd.set_option('display.width',250); pd.set_option('display.max_rows',300); pd.set_option('display.max_columns',30)
z=pd.read_pickle("_horses_enriched.pkl").rename(columns={'cat':'cat_'})
R=pd.read_pickle("_races_enriched.pkl")
z['score_z']=(z.score - z.groupby('rid').score.transform('mean'))/z.sd_race.replace(0,np.nan)
z['prev_finish_eff']=z.prev_finish
box=z[z.in_box]; out=z[~z.in_box]
def agg_box(g):
    return pd.Series(dict(
        box_age=g.age.mean(), box_career=g.career_starts.mean(), box_days=g.days_since.mean(), box_prev_finish=g.prev_finish.mean(),
        box_opp_diff=g.opp_diff.mean(), box_moist_diff=g.moist_diff.mean(), box_moist_absdiff=g.moist_absdiff.mean(),
        box_sled_diff=g.sled_diff.mean(), box_prev_margin=g.prev_margin.mean(), box_prev_adj_margin=g.prev_adj_margin.mean(),
        box_clock_rank=g.best3_adj_time_rank.mean(), box_prevclock_rank=g.prev_adj_time_rank.mean(),
        box_prev_dnf=g.prev_dnf.mean(), box_jockey_upgrade=g.jockey_upgrade.mean(), box_sled_per_bw=g.sled_per_bw.mean(),
        box_noprev=g.prev_rid.isna().mean(), box_layoff60=(g.days_since>=60).mean(), box_short7=(g.days_since<=7).mean(),
        box_prevbad=(g.prev_finish>=6).mean(), box_score_z=g.score_z.mean(), box_last5=g.last5_fs_mean.mean(),
        box_career_top3=g.career_top3.mean() if 'career_top3' in g else np.nan,
        box_debut_or_thin=(g.career_starts<=2).mean(),
    ))
B=box.groupby('rid').apply(agg_box, include_groups=False).reset_index()
def agg_out(g):
    return pd.Series(dict(out_clock_rank=g.best3_adj_time_rank.mean(), out_prev_margin=g.prev_margin.mean(), out_days=g.days_since.mean(),
                          out_opp_diff=g.opp_diff.mean(), out_prev_finish=g.prev_finish.mean()))
O=out.groupby('rid').apply(agg_out, include_groups=False).reset_index()
# placed outsiders
po=out[out.placed_]
def agg_po(g):
    return pd.Series(dict(po_n=len(g), po_rank_mean=g.model_rank.mean(), po_rank_max=g.model_rank.max(), po_rank_min=g.model_rank.min(),
        po_clock_rank=g.best3_adj_time_rank.mean(), po_prev_margin=g.prev_margin.mean(), po_days=g.days_since.mean(), po_opp_diff=g.opp_diff.mean(),
        po_prev_finish=g.prev_finish.mean(), po_jockey_upgrade=g.jockey_upgrade.mean(), po_score_z=g.score_z.mean()))
PO=po.groupby('rid').apply(agg_po, include_groups=False).reset_index()
# failed box horses (box and not placed)
fb=box[~box.placed_]
FB=fb.groupby('rid').agg(fb_finish_mean=('finish','mean'), fb_n=('finish','size')).reset_index()
RR=R.merge(B,on='rid',how='left').merge(O,on='rid',how='left').merge(PO,on='rid',how='left').merge(FB,on='rid',how='left')
RR['clock_rank_gap_box_minus_out']=RR.box_clock_rank-RR.out_clock_rank
# score gap between 3rd and best outsider already gap34_sd
RR.to_pickle("_race_level_features.pkl")

feats={
 'sd':'スコアSD','top3_mass':'top3_mass','gap12_sd':'gap12_sd','gap34_sd':'3位−4位差(SD)','gap13_sd':'gap13_sd','entropy':'エントロピー',
 'box_score_z':'BOX平均スコアz','n_runners':'頭数','race_no':'R番号',
 'box_age':'BOX平均年齢','box_career':'BOX平均出走数','box_days':'BOX平均休養日数','box_prev_finish':'BOX平均前走着順',
 'box_opp_diff':'BOX平均相手強化度(今回−前走)','box_moist_diff':'BOX平均水分変化(今回−前走)','box_moist_absdiff':'BOX平均水分変化絶対値',
 'box_sled_diff':'BOX平均橇増減','box_prev_margin':'BOX平均前走勝ち馬タイム差(秒)','box_prev_adj_margin':'BOX平均前走補正タイム差',
 'box_clock_rank':'BOX平均持ち時計順位(補正best3)','box_prevclock_rank':'BOX平均前走補正時計順位',
 'box_prev_dnf':'BOX前走DNF率','box_jockey_upgrade':'BOX平均鞍上強化','box_sled_per_bw':'BOX体重あたり橇',
 'box_noprev':'BOX前走なし率','box_layoff60':'BOX休み明け60日+率','box_short7':'BOX連闘圏7日以内率','box_prevbad':'BOX前走6着以下率',
 'box_debut_or_thin':'BOX出走2戦以下率','race_noprev_share':'レース前走なし馬比率','race_thin_share':'レース薄キャリア比率',
 'out_prevbad_n':'BOX外前走大敗馬数','moist_jump_prevday':'前日平均からの水分変化絶対値','temp_c':'気温(発走前)','post_hour':'発走時刻',
 'clock_rank_gap_box_minus_out':'持ち時計順位 BOX−BOX外',
 'fb_finish_mean':'沈んだBOX馬の平均着順(事後)',
}
def cohen(a,b):
    a=a.dropna(); b=b.dropna()
    if len(a)<5 or len(b)<5: return np.nan
    s=np.sqrt(((len(a)-1)*a.var()+(len(b)-1)*b.var())/(len(a)+len(b)-2))
    return (a.mean()-b.mean())/s if s>0 else np.nan
rows=[]
base=RR[RR.cat!='同着例外']
for scope,df in [('全期間',base),('≤3歳',base[base.layer=='≤3歳']),('≥4歳平場',base[base.layer=='≥4歳平場']),
                 ('≤3歳ゲート通過',base[(base.layer=='≤3歳')&base.gate3])]+[(str(y),base[base.year==y]) for y in (2023,2024,2025,2026)]:
    g0=df[df.cat=='0頭絡み']; g1=df[df.cat=='1頭絡み']; g2=df[df.cat=='2頭絡み']; g3=df[df.cat=='的中']; g12=df[df.cat.isin(['1頭絡み','2頭絡み'])]
    for f,lab in feats.items():
        if f not in df: continue
        rows.append(dict(scope=scope, feature=f, label=lab, n0=g0[f].notna().sum(),
            m0=g0[f].mean(), m1=g1[f].mean(), m2=g2[f].mean(), m3=g3[f].mean(), m12=g12[f].mean(),
            d_0_vs_1=cohen(g0[f],g1[f]), d_0_vs_2=cohen(g0[f],g2[f]), d_0_vs_12=cohen(g0[f],g12[f]), d_0_vs_3=cohen(g0[f],g3[f]), d_1_vs_2=cohen(g1[f],g2[f])))
T=pd.DataFrame(rows)
T.to_csv("t2_box_side_four_group_comparison.csv",index=False)
full=T[T.scope=='全期間'].copy()
full['absd']=full.d_0_vs_12.abs()
full=full.sort_values('absd',ascending=False)
print(full[['label','m0','m1','m2','m3','d_0_vs_1','d_0_vs_2','d_0_vs_12','d_0_vs_3']].round(3).to_string())
# year reproducibility of sign
piv=T.pivot(index='label',columns='scope',values='d_0_vs_12')
print(piv.round(3).loc[full.label].to_string())
piv.round(4).to_csv("t2_effect_by_scope.csv")
