import pandas as pd, numpy as np
from scipy import stats
pd.set_option('display.width',250); pd.set_option('display.max_rows',300); pd.set_option('display.max_columns',30)
z=pd.read_pickle("_horses_enriched.pkl").rename(columns={'cat':'cat_'})
R=pd.read_pickle("_race_level_features.pkl")
z=z.drop(columns=[c for c in ['cat'] if c in z]).merge(R[['rid','cat','gate3','year']].rename(columns={'year':'ryear'}),on='rid',how='left')
z['year']=z.ryear
# ---------- trainer prior stats (point-in-time, strictly earlier dates) ----------
z=z.sort_values(['date','race_no','umaban']).reset_index(drop=True)
z['t3']=z.placed_.astype(float)
# trainer cumulative by date
tr=z[z.trainer.notna()].groupby(['trainer','date']).agg(n=('t3','size'), k=('t3','sum')).reset_index().sort_values(['trainer','date'])
tr['cn']=tr.groupby('trainer').n.cumsum()-tr.n; tr['ck']=tr.groupby('trainer').k.cumsum()-tr.k
tr['trainer_top3_prior']=np.where(tr.cn>=20,(tr.ck+3*0.32)/(tr.cn+3),np.nan)
z=z.merge(tr[['trainer','date','trainer_top3_prior','cn']].rename(columns={'cn':'trainer_prior_n'}),on=['trainer','date'],how='left')
# trainer last 30 days
dates=sorted(z.date.unique())
td=z[z.trainer.notna()].groupby(['trainer','date']).agg(n=('t3','size'),k=('t3','sum')).reset_index()
td['dt']=pd.to_datetime(td.date)
res=[]
for t,g in td.groupby('trainer'):
    g=g.sort_values('dt'); dts=g.dt.values; n=g.n.values; k=g.k.values
    cn=np.r_[0,np.cumsum(n)]; ck=np.r_[0,np.cumsum(k)]
    lo=np.searchsorted(dts, dts-np.timedelta64(30,'D'), side='left'); hi=np.searchsorted(dts, dts, side='left')
    nn=cn[hi]-cn[lo]; kk=ck[hi]-ck[lo]
    res.append(pd.DataFrame({'trainer':t,'date':g.date.values,'trainer_30d_n':nn,'trainer_30d_top3':np.where(nn>=8,kk/np.maximum(nn,1),np.nan)}))
z=z.merge(pd.concat(res),on=['trainer','date'],how='left')
# stable multi-runner
z['stable_runners']=z.groupby(['rid','trainer']).umaban.transform('size')
# trainer relative within race
z['trainer_top3_rel']=z.trainer_top3_prior - z.groupby('rid').trainer_top3_prior.transform('mean')
z['trainer_30d_rel']=z.trainer_30d_top3 - z.groupby('rid').trainer_30d_top3.transform('mean')

# ---------- derived flags ----------
z['score_z']=(z.score - z.groupby('rid').score.transform('mean'))/z.sd_race.replace(0,np.nan)
z['short_rotation']=(z.days_since<=8).astype(float).where(z.days_since.notna())
z['mid_gap']=((z.days_since>=9)&(z.days_since<=21)).astype(float).where(z.days_since.notna())
z['long_gap']=(z.days_since>=35).astype(float).where(z.days_since.notna())
z['opp_weaker']=(z.opp_diff< -0.02).astype(float).where(z.opp_diff.notna())
z['opp_harder']=(z.opp_diff> 0.02).astype(float).where(z.opp_diff.notna())
z['prev_bad_improve']=((z.prev_finish>=6)&((z.sled_diff<0)|(z.moist_diff>0.3)|(z.opp_diff< -0.01))).astype(float).where(z.prev_finish.notna())
z['prev_dnf_f']=z.prev_dnf.astype(float)
z['clock_top3']=(z.best3_adj_time_rank<=3).astype(float).where(z.best3_adj_time_rank.notna())
z['prev_close']=(z.prev_margin<=5).astype(float).where(z.prev_margin.notna())
z['moist_wetter']=(z.moist_diff>0.3).astype(float).where(z.moist_diff.notna())
z['moist_drier']=(z.moist_diff< -0.3).astype(float).where(z.moist_diff.notna())
z['sled_down']=(z.sled_diff<0).astype(float).where(z.sled_diff.notna())
z['jock_up']=(z.jockey_upgrade>0.02).astype(float).where(z.jockey_upgrade.notna())
z['no_prev_f']=z.prev_rid.isna().astype(float)
z['thin']=(z.career_starts<=2).astype(float)
z['multi_stable']=(z.stable_runners>=2).astype(float)
z['sled_bw_rel']=z.sled_per_bw - z.groupby('rid').sled_per_bw.transform('mean')
# head-to-head vs current BOX horses: prior meetings
# build history of finishes per horse
Hh=z[['rid','date','horse','finish','status']].copy()
Hh['finish_eff']=np.where(Hh.status=='finished', Hh.finish, 99)
fin_map={(r,h):f for r,h,f in zip(Hh.rid,Hh.horse,Hh.finish_eff)}
hist={}
for h,g in Hh.sort_values('rid').groupby('horse'):
    hist[h]=list(zip(g.rid.values,g.finish_eff.values))
box_members=z[z.in_box].groupby('rid').horse.apply(list).to_dict()
def h2h(row):
    if row.in_box: return np.nan
    bm=box_members.get(row.rid,[])
    past=hist.get(row.horse,[])
    wins=0; n=0
    for prid,pf in past:
        if prid>=row.rid: break
        for b in bm:
            bf=fin_map.get((prid,b))
            if bf is None: continue
            if pf>=99 and bf>=99: continue
            n+=1; wins+= (pf<bf)
    return wins/n if n>=2 else np.nan
out_idx=z.index[~z.in_box]
z['h2h_vs_box']=np.nan
z.loc[out_idx,'h2h_vs_box']=[h2h(z.loc[i]) for i in out_idx]
z['h2h_beat_box']=(z.h2h_vs_box>=0.5).astype(float).where(z.h2h_vs_box.notna())
print("h2h coverage among outside", z.loc[out_idx,'h2h_vs_box'].notna().mean())
z.to_pickle("_horses_enriched2.pkl")

FE={
 'best3_adj_time_rank':'持ち時計順位(水分・橇補正best3, 小=速い)','prev_adj_time_rank':'前走補正時計順位','prev_margin':'前走勝ち馬とのタイム差(秒)',
 'best3_margin':'近3走ベスト勝ち馬タイム差(秒)','clock_top3':'持ち時計レース内上位3',
 'prev_close':'前走5秒以内差','days_since':'休養日数','short_rotation':'中8日以内','long_gap':'35日以上休み',
 'opp_diff':'相手強化度(今回−前走, +=強化)','opp_weaker':'相手弱化(−0.02未満)','prev_dnf_f':'前走DNF','prev_bad_improve':'前走大敗後の条件好転',
 'jockey_upgrade':'鞍上強化(今回−前走騎手3着内率)','jock_up':'鞍上強化あり','sled_diff':'橇増減','sled_down':'橇減',
 'sled_bw_rel':'体重あたり橇(レース平均差)','moist_diff':'水分変化(今回−前走, 公式=事後参考)','band_fit_diff':'得意水分帯適合',
 'prev_bw_rel':'前走馬体重レース内相対','career_starts':'出走数','thin':'出走2戦以下','no_prev_f':'前走なし',
 'age':'年齢','prev_finish':'前走着順','last5_fs_mean':'近5走着順スコア','career_fs_mean':'通算出走スコア',
 'adj_scratch':'取消・除外の隣枠','umaban':'馬番','gate':'枠',
 'trainer_top3_rel':'調教師3着内率(過去累積, レース平均差)','trainer_30d_rel':'調教師直近30日3着内率(レース平均差)','multi_stable':'同厩舎複数出走',
 'h2h_vs_box':'BOX馬との過去直接対決先着率','h2h_beat_box':'直接対決で五分以上',
 'layer_change':'クラス変動',
}
rows=[]
outs=z[~z.in_box].copy()
def auc(x,y):
    m=x.notna()&y.notna(); x=x[m]; y=y[m]
    if y.sum()<5 or (1-y).sum()<5: return np.nan, int(m.sum())
    r=stats.rankdata(x); n1=y.sum(); n0=len(y)-n1
    return (r[y==1].sum()-n1*(n1+1)/2)/(n1*n0), int(m.sum())
scopes=[('全期間',outs),('≤3歳',outs[outs.layer=='≤3歳']),('≥4歳平場',outs[outs.layer=='≥4歳平場'])]+[(str(y),outs[outs.year==y]) for y in (2023,2024,2025,2026)]
for sname,df in scopes:
    for grp,sub in [('BOX外全体',df),('0頭絡みレースのBOX外',df[df.cat=='0頭絡み']),('1頭絡みレースのBOX外',df[df.cat=='1頭絡み']),('2頭絡みレースのBOX外',df[df.cat=='2頭絡み'])]:
        for f,lab in FE.items():
            a,n=auc(sub[f], sub.placed_.astype(float))
            # within model rank strata: pooled AUC by averaging rank-specific AUC weighted
            wa=[]; wn=[]
            for rk,ss in sub.groupby('model_rank'):
                aa,nn=auc(ss[f], ss.placed_.astype(float))
                if np.isfinite(aa): wa.append(aa*nn); wn.append(nn)
            a_strat=sum(wa)/sum(wn) if wn else np.nan
            pl=sub[sub.placed_]; np_=sub[~sub.placed_]
            rows.append(dict(scope=sname, group=grp, feature=f, label=lab, n=n, auc=a, auc_within_model_rank=a_strat,
                             placed_mean=pl[f].mean(), unplaced_mean=np_[f].mean(), placed_rate=sub.placed_.mean()))
T=pd.DataFrame(rows); T.to_csv("t3_boxout_feature_auc.csv",index=False)
f0=T[(T.scope=='全期間')]
for grp in ['0頭絡みレースのBOX外','BOX外全体']:
    s=f0[f0.group==grp].copy(); s['dev']=(s.auc_within_model_rank-0.5).abs(); s=s.sort_values('dev',ascending=False)
    print("=====",grp); print(s[['label','n','auc','auc_within_model_rank','placed_mean','unplaced_mean']].round(3).to_string())
pv=T[T.group=='0頭絡みレースのBOX外'].pivot(index='label',columns='scope',values='auc_within_model_rank')
print(pv.round(3).to_string()); pv.round(4).to_csv("t3_auc_by_scope_zero_races.csv")
