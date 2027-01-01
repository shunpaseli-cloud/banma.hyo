import pandas as pd, numpy as np
pd.set_option('display.width',260); pd.set_option('display.max_rows',500); pd.set_option('display.max_columns',40)
RS=pd.read_pickle("_race_signals.pkl"); R0=pd.read_pickle("_races_enriched.pkl")
sigcols=[c for c in RS.columns if c not in R0.columns]
RR=R0.merge(RS[['rid']+sigcols],on='rid',how='left')
RR['is0']=(RR.cat=='0頭絡み').astype(int)
RR['y']=RR.year
rng=np.random.default_rng(20261228)

# candidate skip rules (skip = do not bet). thresholds from quantiles on learning only; use fixed interpretable thresholds too
def rules_for(learn):
    q=lambda c,p: float(learn[c].quantile(p))
    R={}
    R['見送らない(基準)']=lambda d: pd.Series(False,index=d.index)
    for p in [0.7,0.8,0.9]:
        t=q('box_clock_rank_mean',p); R[f'BOX平均持ち時計順位>={t:.2f}(学習{int(p*100)}%点)']=lambda d,t=t: d.box_clock_rank_mean>=t
    R['時計上位3にBOX馬なし']=lambda d: d.box_clock_top3_n==0
    for k in [5,6,7]:
        R[f'BOX最低持ち時計より速いBOX外馬>={k}頭']=lambda d,k=k: d.out_clock_better_than_worst_box>=k
    for p in [0.8,0.9]:
        t=q('out_h2h_max',p); R[f'BOX外に直接対決先着率>={t:.2f}の馬(学習{int(p*100)}%点)']=lambda d,t=t: d.out_h2h_max>=t
    R['BOX外に直接対決で五分以上の馬>=4頭']=lambda d: d.out_h2h_beat_n>=4
    for p in [0.2,0.3]:
        t=q('sd',p); R[f'スコアSD<={t:.3f}(学習{int(p*100)}%点)']=lambda d,t=t: d.sd<=t
    R['10頭立て']=lambda d: d.n_runners>=10
    R['1-3R']=lambda d: d.race_no<=3
    R['薄キャリア比率>=0.3']=lambda d: d.thin_share>=0.3
    for p in [0.8,0.9]:
        t=q('box_opp_diff',p); R[f'BOX平均相手強化度>={t:.3f}(学習{int(p*100)}%点)']=lambda d,t=t: d.box_opp_diff>=t
    # combos
    t=q('box_clock_rank_mean',0.8)
    R[f'BOX平均持ち時計順位>={t:.2f} かつ 時計上位3にBOX馬なし']=lambda d,t=t: (d.box_clock_rank_mean>=t)&(d.box_clock_top3_n==0)
    R['時計上位3にBOX馬なし かつ 10頭立て']=lambda d: (d.box_clock_top3_n==0)&(d.n_runners>=10)
    return R

def metrics(d, skip):
    keep=d[~skip]
    n=len(keep)
    return dict(対象R=len(d), 見送りR=int(skip.sum()), 購入R=n, 的中=int(keep.hit.sum()),
                的中率=round(keep.hit.mean()*100,2) if n else np.nan,
                回収率=round(keep.pay.sum()/(600*n)*100,2) if n else np.nan,
                **{'0頭絡み':int(keep.is0.sum()), '0頭率':round(keep.is0.mean()*100,2) if n else np.nan,
                   '見送った0頭絡み':int(d[skip].is0.sum()), '見送った的中':int(d[skip].hit.sum()),
                   '見送り群0頭率':round(d[skip].is0.mean()*100,2) if skip.sum() else np.nan})
def boot_diff(d, skip, B=1000):
    # day-block bootstrap of zero-rate difference (kept - all) and hit-rate difference
    days=d.date.unique(); idx={dd:np.where(d.date.values==dd)[0] for dd in days}
    is0=d.is0.values; hit=d.hit.values; sk=skip.values
    dz=[]; dh=[]
    for _ in range(B):
        pick=rng.choice(days,len(days),replace=True)
        ii=np.concatenate([idx[p] for p in pick])
        k=~sk[ii]
        if k.sum()==0: continue
        dz.append(is0[ii][k].mean()-is0[ii].mean()); dh.append(hit[ii][k].mean()-hit[ii].mean())
    return np.percentile(dz,[2.5,97.5])*100, np.percentile(dh,[2.5,97.5])*100

splits={
 'S1': dict(learn=RR.y<=2024, sel=RR.y==2025, tests={'テスト2026':RR.y==2026}),
 'S2': dict(learn=RR.y<=2025, sel=(RR.y==2026)&(RR.date<'2026-07-01'), tests={'テスト2026後半':(RR.y==2026)&(RR.date>='2026-07-01')}),
 'S3a': dict(learn=RR.y==2023, sel=RR.y==2023, tests={'テスト2024':RR.y==2024}),
 'S3b': dict(learn=RR.y<=2024, sel=RR.y<=2024, tests={'テスト2025':RR.y==2025}),
 'S3c': dict(learn=RR.y<=2025, sel=RR.y<=2025, tests={'テスト2026':RR.y==2026}),
}
universes={'全レース': pd.Series(True,index=RR.index),
           '12/29推奨ルール通過': RR.reco_1229.astype(bool),
           '≤3歳ゲート通過': (RR.layer=='≤3歳')&RR.gate3,
           '≥4歳平場': RR.layer=='≥4歳平場'}
allrows=[]; selrows=[]
for uname,um in universes.items():
    for sname,sp in splits.items():
        learn=RR[um & sp['learn']]
        R=rules_for(learn)
        sel=RR[um & sp['sel']]
        # selection: among rules skipping 5-40% on selection, choose max reduction of zero rate on kept, tie -> higher kept hit rate
        cand=[]
        for rn,fn in R.items():
            if rn.startswith('見送らない'): continue
            sk=fn(sel).fillna(False).astype(bool)
            frac=sk.mean()
            if frac<0.05 or frac>0.40: continue
            m=metrics(sel,sk); base=metrics(sel,pd.Series(False,index=sel.index))
            cand.append((m['0頭率']-base['0頭率'], -m['的中率'], rn))
        cand.sort()
        chosen=cand[0][2] if cand else None
        selrows.append(dict(universe=uname, split=sname, chosen=chosen, sel_delta_zero=round(cand[0][0],2) if cand else None,
                            top3=[(c[2],round(c[0],2)) for c in cand[:3]]))
        evalsets=dict(sp['tests']); 
        if sname=='S3c': evalsets['確認期間']=(RR.date>='2025-01-01')&(RR.date<='2026-11-07')
        for tn,tm in evalsets.items():
            d=RR[um & tm]
            for rn in ['見送らない(基準)']+([chosen] if chosen else [])+['時計上位3にBOX馬なし','BOX最低持ち時計より速いBOX外馬>=6頭']:
                if rn not in R: continue
                sk=R[rn](d).fillna(False).astype(bool)
                m=metrics(d,sk)
                role='基準' if rn.startswith('見送らない') else ('選別採用' if rn==chosen else '固定候補')
                rec=dict(universe=uname, split=sname, eval=tn, rule=rn, role=role, **m)
                if role!='基準' and sk.sum()>0:
                    (zl,zh),(hl,hh)=boot_diff(d,sk,600)
                    rec.update({'0頭率差CI下限':round(zl,2),'0頭率差CI上限':round(zh,2),'的中率差CI下限':round(hl,2),'的中率差CI上限':round(hh,2)})
                allrows.append(rec)
                if ln_layers:=True:
                    for ln in ['≤3歳','≥4歳平場','重賞']:
                        if uname in ('≤3歳ゲート通過','≥4歳平場') : break
                        dd=d[d.layer==ln]
                        if len(dd)==0: continue
                        sk2=R[rn](dd).fillna(False).astype(bool)
                        allrows.append(dict(universe=uname, split=sname, eval=tn, rule=rn, role=role, layer=ln, **metrics(dd,sk2)))
A=pd.DataFrame(allrows); A['layer']=A.layer.fillna('合計')
A.to_csv("t4_skip_rules_multisplit.csv",index=False)
SEL=pd.DataFrame(selrows); SEL.to_csv("t4_skip_rule_selection.csv",index=False)
print(SEL.to_string())
cols=['universe','split','eval','rule','role','layer','対象R','見送りR','購入R','的中','的中率','回収率','0頭絡み','0頭率','見送った0頭絡み','見送った的中','見送り群0頭率','0頭率差CI下限','0頭率差CI上限','的中率差CI下限','的中率差CI上限']
print(A[A.layer=='合計'][cols].to_string())
