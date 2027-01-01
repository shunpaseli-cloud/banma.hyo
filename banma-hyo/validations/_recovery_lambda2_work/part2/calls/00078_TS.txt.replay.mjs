"use strict";
(async () => {
    const { writeFile } = globalThis.__stub;
    const build = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""≤3歳加点用の特徴量（読むだけ）。基準の出走馬 65,068行にそろえ、レース内z化。point-in-time の簡易監査つき。
F_dnf     : −(過去の競走中止数) / (過去出走数 + 5)   … 中止が少ないほど大きい（d_status_history_v4）
F_breeder : 生産牧場の過去3着内率（縮小推定、f_breeder_owner_prior_v4）
F_owner   : 馬主の過去3着内率（縮小推定、同上）
F_jockey  : 騎手の過去3着内率（縮小推定、g_jockey_runner_all_v4）
欠測はレース内平均（z=0）。"""
import numpy as np, pandas as pd, json
V='/home/workdir/banma-hyo/validations'; OUT=f'{V}/age3_prior_bonus_frozen_20270101_lambda2'; DD='/home/workdir/banma-hyo/data_dig_lambda2/outputs'
d=pd.read_csv(f'{DD}/d_status_history_v4.csv',usecols=['rid','date','umaban','pre_prior_dnf_n','pre_prior_starts'])
f=pd.read_csv(f'{DD}/f_breeder_owner_prior_v4.csv',usecols=['rid','date','umaban','pre_breeder','pre_owner','pre_breeder_starts','pre_owner_starts','pre_breeder_top3_rate_shrunk','pre_owner_top3_rate_shrunk'])
g=pd.read_csv(f'{DD}/g_jockey_runner_all_v4.csv',usecols=['rid','date','umaban','pre_jockey','pre_jockey_prior_rides','pre_jockey_prior_top3_rate_shrunk'])
audit={}
# 監査: 同じ (集計単位, 日付) の行は発走前の値が同じ（同日の結果が混ざっていない）こと、日付順に出走数が減らないこと
for name,df,key,col in [('breeder',f,'pre_breeder','pre_breeder_starts'),('owner',f,'pre_owner','pre_owner_starts'),('jockey',g,'pre_jockey','pre_jockey_prior_rides')]:
    x=df[[key,'date',col]].dropna(subset=[key])
    same=x.groupby([key,'date'])[col].nunique().max()
    y=x.groupby([key,'date'])[col].first().reset_index().sort_values([key,'date'])
    mono=bool((y.groupby(key)[col].diff().fillna(0)>=0).all())
    audit[name]=dict(max_distinct_within_same_day=int(same),monotone_over_dates=mono)
print('audit',audit)
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')[['rid','umaban']]; BH['umaban']=BH.umaban.astype(int)
for x in (d,f,g): x['umaban']=x.umaban.astype(int)
T=BH.merge(d.drop(columns='date'),on=['rid','umaban'],how='left').merge(f.drop(columns='date'),on=['rid','umaban'],how='left').merge(g.drop(columns='date'),on=['rid','umaban'],how='left')
assert len(T)==len(BH)
T['F_dnf']=-(T.pre_prior_dnf_n.fillna(0))/(T.pre_prior_starts.fillna(0)+5)
T['F_breeder']=T.pre_breeder_top3_rate_shrunk; T['F_owner']=T.pre_owner_top3_rate_shrunk; T['F_jockey']=T.pre_jockey_prior_top3_rate_shrunk
cov={}
for c in ['F_dnf','F_breeder','F_owner','F_jockey']:
    cov[c]=float(T[c].notna().mean())
    v=T[c].fillna(T.groupby('rid')[c].transform('mean')).fillna(0)
    gr=v.groupby(T.rid); mu=gr.transform('mean'); sd=gr.transform('std').fillna(0)
    T['z_'+c[2:]]=np.where(sd>1e-12,(v-mu)/sd.where(sd>1e-12,1),0.0)
T.to_pickle(f'{OUT}/_features.pkl'); T.to_csv(f'{OUT}/features.csv',index=False,encoding='utf-8-sig')
json.dump(dict(audit=audit,coverage=cov),open(f'{OUT}/feature_audit.json','w'),ensure_ascii=False,indent=1)
print('coverage',cov)
`;
    const common = `# -*- coding: utf-8 -*-
"""共通: 12月28日 engine.py（読むだけ）で、≤3歳レースだけ本番スコアに w×z を足してBOXを作り直す。"""
import sys, json, itertools, numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/adjusted_time_salvage_20261228')
from engine import Data, agg, composite
V='/home/workdir/banma-hyo/validations'; OUT=f'{V}/age3_prior_bonus_frozen_20270101_lambda2'
BASE=['dnf','breeder','owner','jockey']
SETS=[c for k in (1,2,3) for c in itertools.combinations(BASE,k)]   # 単独4 + 2個6 + 3個4 = 14
WGRID=[0.05,0.1,0.15,0.2,0.3]                                        # 加点の向きは固定（正のみ）
CANDS=[(s,w) for s in SETS for w in WGRID]                          # 70候補
def load():
    D=Data(); T=pd.read_pickle(f'{OUT}/_features.pkl')
    T0=pd.read_pickle(f'{V}/adjusted_time_salvage_20261228/_time_features.pkl')
    assert (T.rid.values==T0.rid.values).all() and (T.umaban.values==T0.umaban.values).all()
    Z={}
    for s in SETS:
        v=T[['z_'+b for b in s]].mean(axis=1); gr=v.groupby(T.rid); sd=gr.transform('std')
        Z['+'.join(s)]=np.where(sd>1e-12,(v-gr.transform('mean'))/sd.where(sd>1e-12,1),0.0)
    D.Z=Z
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig'); assert (RD.rid.values==D.meta.rid.values).all()
    D.meta['band_pre']=RD.band_prerace.values
    return D
def delta(key,w):
    def fn(r,DD):
        if r['rc']['layer']!='≤3歳': return None
        return w*DD.Z[key][r['idx']]
    return fn
def m3(E,m):
    x=agg(E,m); p=E.pay.values[m]; n=int(m.sum()); top=np.sort(p)[::-1][:3]
    x['roi_ex_top3']=round((p.sum()-top.sum())/((n-3)*600)*100,2) if n>3 else None; return x
`;
    const sel = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""候補70個（特徴量の組14 × 重み5）を全レースで評価してキャッシュし、2023年の≤3歳レースの成績だけで1つ選び、frozen_rule.json に保存する。
選択基準: 2023年≤3歳レースでの複合基準（的中率差pt + 回収率差pt/10 − 0頭絡み率差pt）最大。同点は小さい重み。どれも0以下なら「加点なし」。
前向き（拡大型・移動窓）で使う候補集合と基準も、ここで一緒に固定する。"""
import os, sys, json, pickle, datetime, numpy as np, pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import load, delta, CANDS, SETS, WGRID, composite, m3, OUT
D=load(); meta=D.meta; B=D.evaluate(None); assert B.hit.sum()==456
cache={(('+'.join(s)),w):D.evaluate(delta('+'.join(s),w)) for s,w in CANDS}
pickle.dump(dict(base=B,cache=cache),open(f'{OUT}/_eval_cache.pkl','wb'))
m23=(meta.date.values<='2023-12-31')&(meta.layer.values=='≤3歳')
log=[]; best=None
for k,E in cache.items():
    c=composite(E,B,m23); x=m3(E,m23); log.append(dict(feature_set=k[0],w=k[1],composite_2023=round(c,4),**{a+'_2023':b for a,b in x.items()}))
    key=(round(c,9),-k[1])
    if best is None or key>best[0]: best=(key,k,x)
pd.DataFrame(log).to_csv(f'{OUT}/selection_grid_2023_le3.csv',index=False,encoding='utf-8-sig')
chosen=None if best[0][0]<=0 else dict(feature_set=best[1][0],w=best[1][1],metrics_2023_le3=best[2])
rule=dict(saved_at_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),selection_data='2023年1月2日〜12月31日の≤3歳レース（1,018R）のみ',
  criterion='複合基準（的中率差pt + 回収率差pt/10 − 0頭絡み率差pt）最大、同点は小さい重み。すべて0以下なら加点なし',
  candidates_total=len(CANDS),feature_sets=['+'.join(s) for s in SETS],weights=WGRID,
  application='≤3歳レースの全出走馬に w × z（選んだ特徴量のレース内zの平均を再z化）を本番スコアのレース内z単位で加算し、本番と同じ方法でBOXを作り直す。他の層は本番のまま',
  baseline_2023_le3=m3(B,m23),chosen=chosen,
  forward_protocol=dict(candidates='同じ70候補',criterion='同じ複合基準（学習期間の≤3歳レース）',expanding=['2023→2024','2023〜2024→2025','2023〜2025→2026'],rolling=['2023→2024','2024→2025','2025→2026']))
p=f'{OUT}/frozen_rule.json'
if os.path.exists(p): raise SystemExit('frozen_rule.json は既にある')
json.dump(rule,open(p,'w'),ensure_ascii=False,indent=1); print(json.dumps(rule,ensure_ascii=False,indent=1))
`;
    await Promise.all([writeFile({ path: O + "/build_features.py", contents: build }), writeFile({ path: O + "/common.py", contents: common }), writeFile({ path: O + "/select_freeze_2023.py", contents: sel })]);
    const r4 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 build_features.py 2>&1 | tail -5 && PYTHONDONTWRITEBYTECODE=1 nohup python3 select_freeze_2023.py > select_freeze_2023.log 2>&1 & sleep 5; grep -rln "113.20" /home/workdir/banma-hyo/validations/*/report.md /home/workdir/banma-hyo/data_dig_lambda2/*.md 2>/dev/null | head -5`, block_until_ms: 300000 });
    console.log(r4.stdout, r4.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
