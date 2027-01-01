#!/usr/bin/env python3
# 柱3評価・柱4差分解剖。選定は2025内部検証のみで固定済み（ens_bestlin_bestnl）。
import json, warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
import pillar3_fast as P
H=P.H; B=P.B
mem=json.load(open('p3_ens_members.json'))
sel=pd.read_csv('p3_model_selection_2025.csv')
cfgmap={c['name']:c for c in P.configs}
yr=P.yr
def model_scores(train_mask):
    out={}
    for nm in [mem['best_lin'], mem['best_nl'], 'logit_rel_only_C0.01', 'hgbclf_raw+rel_it100']:
        s,m,cols=P.fit_predict(cfgmap[nm], train_mask)
        out[nm]=(s,m,cols)
    out['ens']=(P.rank_in_race(out[mem['best_lin']][0])+P.rank_in_race(out[mem['best_nl']][0]), None, None)
    return out

# 1) 2023-2024学習（選定時と同じ）
S2324=model_scores(yr<=2024)
# 2) 展開版 2023-2025学習
S2325=model_scores(yr<=2025)
# 3) ウォークフォワード OOF: 2024←2023学習, 2025←2023-24学習, 2026←2023-25学習
S2023=model_scores(yr<=2023)

evals={}
for tag,S in [('train2324',S2324),('train2325',S2325),('train2023',S2023)]:
    for nm,(s,_,_) in S.items():
        E=P.evaluate(s); E['model']=nm; E['fit']=tag
        evals[(tag,nm)]=E
        print(tag,nm,'done',flush=True)

base=B[['rid','date','layer','hit','pay','box']].copy()
base['k']=base.rid.map(H[H.in_box].groupby('rid').placed.sum()).astype(int)
base['year']=base.date.str[:4].astype(int)
def period_masks(df):
    d=df.date
    return {'2025年内部検証':df.year==2025,'2026年テスト':df.year==2026,
            '確認期間（2025年1月1日〜2026年11月7日）':(d>='2025-01-01')&(d<='2026-11-07'),
            '全期間（2023年1月2日〜2026年12月21日）':df.year>=2023,
            '2023〜2024年':df.year<=2024}
LAYERS=['≤3歳','≥4歳平場','重賞','3層合計']
def metrics(df):
    n=len(df)
    if n==0: return dict(races=0,hits=0,hit_rate=np.nan,roi=np.nan,zero=0,zero_rate=np.nan)
    return dict(races=n,hits=int(df.hit.sum()),hit_rate=100*df.hit.mean(),roi=100*df.pay.sum()/(600*n),zero=int((df.k==0).sum()),zero_rate=100*(df.k==0).mean())

# 構成: 
#  A) 選定モデル（2023-24学習）: 2025, 2026 はOOS。全期間は2023-24が学習内。
#  B) 展開版（2023-25学習）: 2026 OOS。
#  C) ウォークフォワードOOF: 2024(←2023), 2025(←2023-24), 2026(←2023-25)。2023は学習内のため除外し「OOF 2024〜2026年」とする
models_eval={'現行 H_prev_all3':base}
for nm in ['ens',mem['best_lin'],mem['best_nl'],'logit_rel_only_C0.01','hgbclf_raw+rel_it100']:
    E=evals[('train2324',nm)].merge(base[['rid','date','layer','year']],on='rid'); models_eval[f'ZB {nm}（2023〜2024年学習）']=E
    E2=evals[('train2325',nm)].merge(base[['rid','date','layer','year']],on='rid'); models_eval[f'ZB {nm}（展開版 2023〜2025年学習）']=E2
    parts=[]
    for tag,yy in [('train2023',2024),('train2324',2025),('train2325',2026)]:
        e=evals[(tag,nm)].merge(base[['rid','date','layer','year']],on='rid'); parts.append(e[e.year==yy])
    models_eval[f'ZB {nm}（ウォークフォワードOOF）']=pd.concat(parts)

rows=[]
for mname,df in models_eval.items():
    for pname,pm in period_masks(df).items():
        if 'ウォークフォワード' in mname and pname in ('全期間（2023年1月2日〜2026年12月21日）','2023〜2024年'):
            pname2=pname+' ※OOFは2024年以降のみ'
        else: pname2=pname
        for L in LAYERS:
            dd=df[pm] if L=='3層合計' else df[pm & (df.layer==L)]
            rows.append(dict(model=mname,period=pname2,layer=L,**metrics(dd)))
M=pd.DataFrame(rows)
M.to_csv('p3_metrics_by_period_layer.csv',index=False)

# bootstrap
rng=np.random.default_rng(20261228)
def boot(df_m, df_b, B_=2000):
    d=df_b[['rid','date','hit','pay']].merge(df_m[['rid','hit','pay']],on='rid',suffixes=('_b','_m'))
    n=len(d)
    hr_b=d.hit_b.values; hr_m=d.hit_m.values; p_b=d.pay_b.values; p_m=d.pay_m.values
    res={}
    idx=rng.integers(0,n,(B_,n))
    dhr=(hr_m[idx].mean(1)-hr_b[idx].mean(1))*100
    droi=(p_m[idx].sum(1)-p_b[idx].sum(1))/(600*n)*100
    res['race']=(np.percentile(dhr,[2.5,97.5]),np.percentile(droi,[2.5,97.5]))
    days=d.date.values; ud=np.unique(days); gi=pd.Series(np.arange(len(ud)),index=ud).loc[days].values
    # day aggregates
    agg=pd.DataFrame({'g':gi,'hb':hr_b,'hm':hr_m,'pb':p_b,'pm':p_m,'n':1}).groupby('g').sum()
    D=len(ud); di=rng.integers(0,D,(B_,D))
    nn=agg.n.values[di].sum(1)
    dhr=(agg.hm.values[di].sum(1)-agg.hb.values[di].sum(1))/nn*100
    droi=(agg.pm.values[di].sum(1)-agg.pb.values[di].sum(1))/(600*nn)*100
    res['day']=(np.percentile(dhr,[2.5,97.5]),np.percentile(droi,[2.5,97.5]))
    return res
brows=[]
for mname,df in models_eval.items():
    if mname.startswith('現行'): continue
    for pname,pm in period_masks(df).items():
        dm=df[pm]; db=base[period_masks(base)[pname]]
        if len(dm)==0: continue
        r=boot(dm,db)
        mb=metrics(db); mm=metrics(dm)
        brows.append(dict(model=mname,period=pname,races=len(dm),base_hits=mb['hits'],model_hits=mm['hits'],d_hits=mm['hits']-mb['hits'],
            base_hit_rate=mb['hit_rate'],model_hit_rate=mm['hit_rate'],base_roi=mb['roi'],model_roi=mm['roi'],
            d_hit_rate=mm['hit_rate']-mb['hit_rate'],d_roi=mm['roi']-mb['roi'],
            race_dhr_lo=r['race'][0][0],race_dhr_hi=r['race'][0][1],race_droi_lo=r['race'][1][0],race_droi_hi=r['race'][1][1],
            day_dhr_lo=r['day'][0][0],day_dhr_hi=r['day'][0][1],day_droi_lo=r['day'][1][0],day_droi_hi=r['day'][1][1]))
BO=pd.DataFrame(brows); BO.to_csv('p3_bootstrap_vs_current.csv',index=False)

# 柱4: 差分
d4=[]
for mname,df in models_eval.items():
    if mname.startswith('現行'): continue
    j=base[['rid','date','layer','year','hit','k']].merge(df[['rid','hit','k']],on='rid',suffixes=('_cur','_zb'))
    for pname,pm in period_masks(j).items():
        jj=j[pm]
        for L in LAYERS:
            x=jj if L=='3層合計' else jj[jj.layer==L]
            miss=x[x.hit_cur==0]
            row=dict(model=mname,period=pname,layer=L,races=len(x),
                cur_hit=int(x.hit_cur.sum()),zb_hit=int(x.hit_zb.sum()),both=int(((x.hit_cur==1)&(x.hit_zb==1)).sum()),
                new_hit=int(((x.hit_cur==0)&(x.hit_zb==1)).sum()),lost_hit=int(((x.hit_cur==1)&(x.hit_zb==0)).sum()),
                same_box=int((base.set_index('rid').loc[x.rid,'box'].values==df.set_index('rid').loc[x.rid,'box'].values).sum()))
            for kk in [0,1,2]:
                mk=miss[miss.k_cur==kk]
                row[f'cur_miss_k{kk}']=len(mk); row[f'zb_hit_cur_miss_k{kk}']=int(mk.hit_zb.sum())
            d4.append(row)
D4=pd.DataFrame(d4); D4.to_csv('p4_diff_vs_current.csv',index=False)

# 保存: 予測
for (tag,nm),E in evals.items():
    E.to_csv(f'pred_{tag}_{nm}.csv',index=False)

# 重要度: permutation（2026年テスト、2023-24学習モデル）レース単位でシャッフルではなく行単位。指標: 3着内AUC低下 と 三連単BOX的中低下
from sklearn.metrics import roc_auc_score
imp_rows=[]
test_mask=(yr==2026)
for nm in [mem['best_lin'],mem['best_nl']]:
    s,m,cols=S2324[nm]
    cfg=cfgmap[nm]
    X,Z,xc,zc=P.design(cfg['set'], yr<=2024)
    M_=Z if cfg['kind'] in ('logit','ridge') else X
    def pred(MM):
        if cfg['kind']=='logit': return m.predict_proba(MM)[:,1]
        if cfg['kind']=='ridge': return m.predict(MM)
        if cfg['kind'] in ('hgbclf','rfclf'): return m.predict_proba(MM)[:,1]
        return m.predict(MM)
    y=H.y.values
    base_auc=roc_auc_score(y[test_mask],s[test_mask])
    E0=P.evaluate(s); E0['year']=B.date.str[:4].astype(int).values
    base_hits=int(E0[E0.year==2026].hit.sum())
    for j,c in enumerate(cols):
        da=[]; dh=[]
        for rep in range(3):
            MM=M_.copy()
            perm=rng.permutation(np.where(test_mask)[0])
            MM[test_mask,j]=M_[perm,j]
            sp=pred(MM)
            da.append(base_auc-roc_auc_score(y[test_mask],sp[test_mask]))
            Ep=P.evaluate(sp); Ep['year']=E0.year.values
            dh.append(base_hits-int(Ep[Ep.year==2026].hit.sum()))
        imp_rows.append(dict(model=nm,feature=c,auc_drop=np.mean(da),hits_drop=np.mean(dh),base_auc=base_auc,base_hits_2026=base_hits))
    print('perm',nm,flush=True)
IMP=pd.DataFrame(imp_rows); IMP.to_csv('p4_permutation_importance_2026.csv',index=False)
print('done')
