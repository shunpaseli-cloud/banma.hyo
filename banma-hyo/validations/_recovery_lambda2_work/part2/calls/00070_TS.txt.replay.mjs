"use strict";
(async () => {
    const common = `# -*- coding: utf-8 -*-
"""共通ローダ（読み取り専用）。血統特徴量は pedigree_20270101_lambda2/_pedigree_features_v2.pkl（b_ 由来、その日より前の結果だけで縮小推定）。"""
import json, numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'; OUT=f'{V}/young_sire_4th_20270101_lambda2'
def load():
    B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig'); assert (RD.rid.values==B.rid.values).all()
    B['band_pre']=RD.band_prerace.values
    B['pays']=RD.pays.map(lambda s:[(frozenset(int(x) for x in c),float(y)) for c,y in json.loads(s)])
    B['top3set']=RD.top3set.map(lambda s:frozenset(json.loads(s)))
    B['boxset']=B.box.map(lambda s:frozenset(int(x) for x in s.split('-')))
    T=pd.read_pickle(f'{V}/pedigree_20270101_lambda2/_pedigree_features_v2.pkl')[['rid','umaban','score','horse','own_n','sire_n','sire_win','pre_sire']]
    T['umaban']=T.umaban.astype(int)
    box=dict(zip(B.rid,B.boxset))
    T['in_box']=[u in box[r] for r,u in zip(T.rid,T.umaban)]
    T=T.sort_values(['rid','score','umaban'],ascending=[True,False,True])
    T['out_rank']=np.where(T.in_box,0,T.groupby('rid').in_box.transform(lambda s:(~s).cumsum()))  # BOX外での順位（1=モデル4位）
    base=np.c_[B.hit.values,B.pay.values.astype(float),np.full(len(B),600.0),B.zero.values]
    return B,T,base
def pick(T,maxn,scope,thr,minn):
    """条件を満たす候補のうち父の勝率が最大の馬（同点はスコア上位）。rid->umaban"""
    c=T[(~T.in_box)&(T.own_n<=maxn)&(T.sire_win>=thr)&(T.sire_n>=minn)]
    if scope=='4-7': c=c[c.out_rank<=4]
    c=c.sort_values(['rid','sire_win','score'],ascending=[True,False,False]).drop_duplicates('rid')
    return dict(zip(c.rid,c.umaban.astype(int)))
def box_outcome(B,i,extra):
    b=B.boxset.values[i]|set(extra); k=len(b)
    pay=sum(y for c,y in B.pays.values[i] if c<=b); pts={3:6,4:24,5:60}[k]
    return int(pay>0),pay,pts*100.0,int(len(b&B.top3set.values[i])==0)
def apply(B,base,add):
    """add: rid -> list of extra umaban"""
    M=base.copy(); idx={r:i for i,r in enumerate(B.rid)}
    for r,ex in add.items():
        if ex: M[idx[r]]=box_outcome(B,idx[r],ex)
    return M
def metr(M,m):
    x=M[m]; st=x[:,2].sum(); pay=x[:,1].sum(); n=int(m.sum()); o=np.argsort(-x[:,1])[:3]
    return dict(races=n,hits=int(x[:,0].sum()),hit_rate=round(x[:,0].sum()/n*100,2) if n else None,stake=int(st),payout=int(pay),
        roi=round(pay/st*100,2) if st else None,zero=int(x[:,3].sum()),roi_ex_top3=round((pay-x[o,1].sum())/(st-x[o,2].sum())*100,2) if st>x[o,2].sum() else None)
`;
    const sel = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""条件の固定（2023年12月31日までのデータだけ）。frozen_rule.json が既にあれば書かない。
候補: 走歴上限 {0,1,2} × 候補範囲 {モデル4〜7位, 4位以下全部} × 父の勝率の下限（2023年の該当候補の sire_win 分位: なし/上位50/30/20/10%、絶対値で固定）
      × 父の産駒数（その日より前の出走数）下限 {0,50,200}
基準: 2023年全レースにルールを当てた回収率（払戻合計/賭け金合計）最大、足すレース30R以上。同点は足すレースが多い方。"""
import json, os, sys, datetime, numpy as np, pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import load, pick, apply, metr, OUT
B,T,base=load()
m23=B.date.values<='2023-12-31'; T23=T[T.rid<'20240101']
bm=metr(base,m23); log=[]; best=None
for maxn in [0,1,2]:
    for scope in ['4-7','all']:
        c=T23[(~T23.in_box)&(T23.own_n<=maxn)]
        if scope=='4-7': c=c[c.out_rank<=4]
        for q in [None,0.5,0.3,0.2,0.1]:
            thr=-1.0 if q is None else float(np.quantile(c.sire_win,1-q))
            for minn in [0,50,200]:
                add=pick(T23,maxn,scope,thr,minn); add={r:[u] for r,u in add.items()}
                M=apply(B,base,add); x=metr(M,m23); n=len(add)
                log.append(dict(max_own_n=maxn,scope=scope,q=q,thr=thr,min_sire_n=minn,added=n,**x))
                if n<30: continue
                k=(x['roi'],n)
                if best is None or k>best[0]: best=(k,dict(max_own_n=maxn,scope=scope,sire_win_quantile_top=q,sire_win_min=thr,min_sire_n=minn,added_2023=n,metrics_2023=x,baseline_2023=bm))
pd.DataFrame(log).to_csv(f'{OUT}/selection_grid_2023.csv',index=False,encoding='utf-8-sig')
rule=dict(saved_at_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),selection_period='2023-01-02〜2023-12-31',
  criterion='2023年全レースの回収率（払戻合計/賭け金合計）最大、足すレース30R以上、同点は足すレースが多い方',
  rule='BOX外（モデル4位以下）で、本人の走歴（2019年以降の出走数）が max_own_n 以下、父の勝率 sire_win ≥ sire_win_min、父の産駒の過去出走数 ≥ min_sire_n の馬のうち、sire_win が最大の馬（同点はH_prev_all3スコア上位）を4頭目に加え、三連単4頭BOX（24点・2,400円）',
  sire_win_definition='父の全産駒の過去出走（そのレースの日付より前、2019年以降）の (勝ち − 1/出走頭数) の合計 ÷ (出走数 + 20)。b_runner_prerace_attrs_2019_2026_v2.csv の父名で集計',
  features_source='pedigree_20270101_lambda2/_pedigree_features_v2.pkl',chosen=best[1])
p=f'{OUT}/frozen_rule.json'
if os.path.exists(p): raise SystemExit('frozen_rule.json は既にある')
json.dump(rule,open(p,'w'),ensure_ascii=False,indent=1); print(json.dumps(rule,ensure_ascii=False,indent=1))
print(pd.DataFrame(log).sort_values('roi',ascending=False).head(8)[['max_own_n','scope','q','min_sire_n','added','hits','roi','roi_ex_top3']].to_string())
`;
    await writeFile({ path: O + "/common.py", contents: common });
    await writeFile({ path: O + "/select_rule_2023.py", contents: sel });
    const r2 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 select_rule_2023.py 2>&1 | tail -45 && sha256sum frozen_rule.json > frozen_rule.sha256` });
    console.log(r2.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
