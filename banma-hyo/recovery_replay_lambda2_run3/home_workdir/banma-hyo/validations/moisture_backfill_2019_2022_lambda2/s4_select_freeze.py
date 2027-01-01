#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階4a: 2020年1月1日〜2023年12月31日の ≥4歳平場だけで選び、frozen_rule_v4.json に保存する（2024年以降は計算しない）。
選び方（新ルール）: 選択期間の ≥4歳平場で「的中数・回収率・上位3レース除き回収率」がすべて基準以上の候補の中から、複合基準
（的中率差pt＋回収率差pt/10−0頭絡み率差pt）が最大のもの。条件を満たす候補が無ければ「何もしない」。同点は小さい重み・強さ。
族ごと（F1/F2/F3）にも同じ条件で1つずつ固定する。記録用に、条件を無視して回収率の伸びが最大の候補も固定する（本命にはしない）。
感度として、2020〜2022年（v4 スコアのみ）で選んだものも固定する。"""
import os, sys, json, pickle, datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from s4_common import *
p=f'{OUT}/frozen_rule_v4.json'
if os.path.exists(p): raise SystemExit('frozen_rule_v4.json は既にある')
if os.path.exists(f'{OUT}/s4_races_feat.pkl'): races=pickle.load(open(f'{OUT}/s4_races_feat.pkl','rb'))
else: races=features(load_races()); pickle.dump(races,open(f'{OUT}/s4_races_feat.pkl','wb'))
dates=np.array([rc['date'] for rc in races]); layer=np.array([rc['layer'] for rc in races])
base=[outcome(rc,rc['s']) for rc in races]
SEL={'main_2020_2023':(dates>='2020-01-01')&(dates<='2023-12-31'),'sens_2020_2022':(dates>='2020-01-01')&(dates<='2022-12-31')}
grid=[]; chosen={}
for sn,sm in SEL.items():
    idx=np.where(sm&(layer=='≥4歳平場'))[0]; b=agg({},base,idx)
    i_rep=np.where(sm&(layer=='≥4歳平場')&(dates<='2022-12-31'))[0]; i_23=np.where(sm&(layer=='≥4歳平場')&(dates>='2023-01-01'))[0]
    h2cache={l:h2_fit(races,idx,l) for l in [1.0,10.0,100.0]}
    rows=[]
    for c in ALL:
        h2m=(h2cache[c[1]][0],h2cache[c[1]][1],c[2]) if c[0]=='h2' else None
        res=run(races,c,idx,h2m); a=agg(res,base,idx); comp=composite(a,b)
        r_rep=agg(res,base,i_rep); b_rep=agg({},base,i_rep); r23=agg(res,base,i_23); b23=agg({},base,i_23)
        fam=[k for k,v in FAMILIES.items() if c in v][0]
        ok=(a['hits']>=b['hits'])&(a['roi']>=b['roi'])&(a['roi_ex_top3']>=b['roi_ex_top3'])
        row=dict(selection=sn,family=fam,cand=cname(c),composite=round(comp,4),ok_all_three=bool(ok),**a,d_hits=a['hits']-b['hits'],d_roi=round(a['roi']-b['roi'],2),d_roi_ex_top3=round(a['roi_ex_top3']-b['roi_ex_top3'],2),d_zero=a['zero']-b['zero'],
                 d_hits_2020_2022=r_rep.get('hits',0)-b_rep.get('hits',0),d_roi_2020_2022=round(r_rep.get('roi',0)-b_rep.get('roi',0),2) if r_rep['races'] else None,
                 d_hits_2023=r23.get('hits',0)-b23.get('hits',0) if r23['races'] else None,d_roi_2023=round(r23.get('roi',0)-b23.get('roi',0),2) if r23['races'] else None)
        grid.append(row); rows.append((c,row))
    def pick(cands,cond):
        best=None
        for c,row in cands:
            if not cond(row): continue
            w=c[2] if not isinstance(c[2],tuple) else c[2][0]
            key=(round(row['composite'],9),-w)
            if best is None or key>best[0]: best=(key,c,row)
        return best
    def pack(bst,sn):
        if bst is None: return None
        c=bst[1]; d=dict(kind=c[0],arg=c[1],param=list(c[2]) if isinstance(c[2],tuple) else c[2],cand=cname(c),metrics_sel=bst[2])
        if c[0]=='h2':
            m,dsd=h2cache[c[1]]; d['h2_model']=[m[0].tolist(),m[1].tolist(),m[2].tolist()]; d['delta_sd']=dsd
        return d
    cond=lambda r: r['ok_all_three'] and r['composite']>0
    chosen[f'{sn}|本命条件つき（全族）']=pack(pick(rows,cond),sn)
    for fam,lst in FAMILIES.items(): chosen[f'{sn}|本命条件つき|{fam}']=pack(pick([(c,r) for c,r in rows if r['family']==fam],cond),sn)
    bst=None
    for c,row in rows:
        key=(row['d_roi'],row['d_hits'])
        if bst is None or key>bst[0]: bst=(key,c,row)
    chosen[f'{sn}|記録用（回収率の伸び最大、条件なし）']=pack(bst,sn)
    chosen[f'{sn}|_baseline']=dict(metrics_sel=b)
G=pd.DataFrame(grid); G.to_csv(f'{OUT}/s4_selection_grid.csv',index=False,encoding='utf-8-sig')
rule=dict(saved_at_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),
  scope='≥4歳平場のレースだけに当てる。他の層は基準のまま',
  selection_main='2020年1月1日〜2023年12月31日（2020〜2022年＝horse_scores_2019_2026_v4.csv、2023年＝既存 H_prev_all3）の ≥4歳平場',
  selection_sensitivity='2020年1月1日〜2022年12月31日（v4 スコアのみ）',
  criterion='的中数・回収率・上位3レース除き回収率がすべて基準以上 かつ 複合基準>0 の候補で複合基準最大。無ければ何もしない',
  candidates=dict(F1=len(F1),F2=len(F2),F3=len(F3),total=len(ALL)),
  adjustment='s + std(s)×調整量（PL効用の尺度を保つ）',
  chosen=chosen,
  evaluation='2024年1月1日〜2026年12月21日を既存 H_prev_all3 に1回だけ（s4_evaluate_once.py）')
json.dump(rule,open(p,'w'),ensure_ascii=False,indent=1,default=float)
for k,v in chosen.items(): print(k, None if v is None else (v.get('cand'), {kk:v['metrics_sel'].get(kk) for kk in ['hits','roi','roi_ex_top3','zero','d_hits','d_roi','composite'] if kk in v['metrics_sel']}))
print('ok_all_three の候補数',G.groupby('selection').ok_all_three.sum().to_dict())
