#!/usr/bin/env python3
# 柱1: 外れレースでの 3着内馬 vs 4着以下馬 の生特徴量直接比較（現行重み・スコア不使用）
# 柱2: 非線形交互作用の探索
import json, numpy as np, pandas as pd
from scipy.stats import rankdata, mannwhitneyu
OUT='.'
H=pd.read_pickle('_zb_horses.pkl').copy()
B=pd.read_csv('../one_hit_vs_zero_hit_20261228/_baseline_race.csv')
RAW=json.load(open('_raw_feature_list.json'))
RAW=[c for c in RAW if c!='career_fs_mean']
B['k']=B.rid.map(H[H.in_box].groupby('rid').placed.sum()).astype(int)
lab=B.set_index('rid')
H['cur_hit']=H.rid.map(lab.hit).astype(int)
H['k']=H.rid.map(lab.k)
H['year']=H.date.str[:4].astype(int)
H['y']=H.placed.astype(int)

def auc(x,y):
    ok=np.isfinite(x); x=x[ok]; y=y[ok]
    n1=y.sum(); n0=len(y)-n1
    if n1==0 or n0==0: return np.nan, np.nan, int(len(y))
    r=rankdata(x); a=(r[y==1].sum()-n1*(n1+1)/2)/(n1*n0)
    try: p=mannwhitneyu(x[y==1], x[y==0], alternative='two-sided').pvalue
    except Exception: p=np.nan
    return a,p,int(len(y))

def within_auc(df, col):
    # レース内AUCの平均（各レースで3着内馬が4着以下馬より上位に来る確率）
    vals=[]
    for rid,g in df.groupby('rid'):
        x=g[col].values.astype(float); y=g.y.values
        ok=np.isfinite(x)
        if ok.sum()<2: continue
        x=x[ok]; y=y[ok]
        n1=y.sum(); n0=len(y)-n1
        if n1==0 or n0==0: continue
        r=rankdata(x); vals.append((r[y==1].sum()-n1*(n1+1)/2)/(n1*n0))
    return float(np.mean(vals)) if vals else np.nan, len(vals)

FE=[(c,'実値') for c in RAW]+[(c+'__rp','レース内順位pct') for c in RAW if c+'__rp' in H.columns]+[(c+'__z','レース内Z') for c in RAW if c+'__z' in H.columns]
miss=H[H.cur_hit==0]
segs={'外れ全体':miss,'0頭絡み':miss[miss.k==0],'1頭絡み':miss[miss.k==1],'2頭絡み':miss[miss.k==2],'全レース(参考)':H}
rows=[]
for seg,df in segs.items():
    for per,dd in [('train',df[df.year<=2025]),('test2026',df[df.year==2026])]:
        for col,kind in FE:
            a,p,n=auc(dd[col].values.astype(float), dd.y.values)
            wa,nr=within_auc(dd,col) if kind!='実値' or True else (np.nan,0)
            m1=dd.loc[dd.y==1,col].mean(); m0=dd.loc[dd.y==0,col].mean()
            rows.append(dict(segment=seg,period=per,feature=col,kind=kind,auc=a,sep=max(a,1-a) if np.isfinite(a) else np.nan,p=p,n=n,
                             within_race_auc=wa,n_races=nr,mean_top3=m1,mean_other=m0,diff=m1-m0))
U=pd.DataFrame(rows)
U.to_csv('p1_univariate_all.csv',index=False)

# ランキング: 外れ全体、レース内AUCの分離力で train と 2026 の最小値
def rank_table(seg, metric):
    s=U[U.segment==seg]
    t=s[s.period=='train'].set_index('feature'); e=s[s.period=='test2026'].set_index('feature')
    out=pd.DataFrame({'kind':t.kind,
        'train_'+metric:t[metric],'test_'+metric:e[metric],
        'train_sep':(t[metric]-0.5).abs()+0.5,'test_sep':(e[metric]-0.5).abs()+0.5,
        'train_pooled_auc':t.auc,'test_pooled_auc':e.auc,'train_p':t.p,'test_p':e.p,
        'train_diff':t['diff'],'test_diff':e['diff']})
    # 方向一致
    out['same_dir']=np.sign(out['train_'+metric]-0.5)==np.sign(out['test_'+metric]-0.5)
    out['min_sep']=out[['train_sep','test_sep']].min(axis=1)
    out.loc[~out.same_dir,'min_sep']=0.5
    return out.sort_values('min_sep',ascending=False)
R1=rank_table('外れ全体','within_race_auc'); R1.to_csv('p1_ranking_miss_all_within.csv')
R1p=rank_table('外れ全体','auc'); R1p.to_csv('p1_ranking_miss_all_pooled.csv')
for seg in ['0頭絡み','1頭絡み','2頭絡み']:
    rank_table(seg,'within_race_auc').to_csv(f'p1_ranking_miss_{seg[0]}.csv')
pd.set_option('display.width',250); pd.set_option('display.max_rows',200)
print(R1.head(30).round(4).to_string())
print(R1p.head(20).round(4).to_string())
