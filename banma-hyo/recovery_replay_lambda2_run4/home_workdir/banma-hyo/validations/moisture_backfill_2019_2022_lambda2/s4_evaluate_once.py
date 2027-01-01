#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階4b: frozen_rule_v4.json の選択を2024年1月1日〜2026年12月21日（既存 H_prev_all3）に1回だけ当てる。s4_eval_run_1/ があれば止まる。"""
import os, sys, json, pickle
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from s4_common import *
D=f'{OUT}/s4_eval_run_1'
if os.path.exists(D): raise SystemExit('s4_eval_run_1 は既にある。やり直さない')
os.makedirs(D)
rule=json.load(open(f'{OUT}/frozen_rule_v4.json'))
races=pickle.load(open(f'{OUT}/s4_races_feat.pkl','rb'))
dates=np.array([rc['date'] for rc in races]); layer=np.array([rc['layer'] for rc in races]); band=np.array([rc['band'] for rc in races]); src=np.array([rc['src'] for rc in races])
base=[outcome(rc,rc['s']) for rc in races]
ev=(dates>='2024-01-01')&(dates<='2026-12-21')&(src=='existing')
b0=agg({},base,np.where(ev)[0]); print('基準 全体',b0)
assert b0['hits']==362 and abs(b0['roi']-96.59)<0.01, '既存基準の再現に失敗'
res={}; seen={}
for name,v in rule['chosen'].items():
    if name.endswith('_baseline'): continue
    if v is None: res[name]=None; continue
    c=(v['kind'],v['arg'],tuple(v['param']) if isinstance(v['param'],list) else v['param'])
    h2m=None
    if c[0]=='h2': m=v['h2_model']; h2m=((np.array(m[0]),np.array(m[1]),np.array(m[2])),v['delta_sd'],c[2])
    k=(v['cand'],name.split('|')[0])
    res[name]=run(races,c,np.where(ev)[0],h2m)
rows=[]
for name,r in [('基準',{})]+[(k,v) for k,v in res.items() if v is not None]:
    for scope,sm in [('全体',ev),('≥4歳平場',ev&(layer=='≥4歳平場'))]:
        sl=[('通算','全体',sm)]+[('年',y,sm&(np.char.startswith(dates.astype(str),y))) for y in ['2024','2025','2026']]+[('水分帯_発走前',b,sm&(band==b)) for b in ['乾<1.8','雨1.8-2.9','重≥3.0']]
        for kind,s,m in sl:
            idx=np.where(m)[0]; a=agg(r,base,idx); b=agg({},base,idx)
            ch=sum(1 for i in idx if i in r and r[i][3]!=base[i][3])
            rows.append(dict(rule=name,cand=(rule['chosen'][name]['cand'] if name!='基準' else ''),scope=scope,kind=kind,slice=s,**a,d_hits=a.get('hits',0)-b.get('hits',0),d_roi=round(a.get('roi',0)-b.get('roi',0),2) if a['races'] else None,
                 d_roi_ex_top3=round((a.get('roi_ex_top3') or 0)-(b.get('roi_ex_top3') or 0),2) if a['races']>3 else None,d_zero=a.get('zero',0)-b.get('zero',0),box_changed=ch))
R=pd.DataFrame(rows); R.to_csv(f'{D}/results.csv',index=False,encoding='utf-8-sig')
none=[k for k,v in res.items() if v is None]; json.dump(dict(no_rule=none),open(f'{D}/no_rule.json','w'),ensure_ascii=False)
pd.set_option('display.width',260); pd.set_option('display.max_rows',500)
print('何もしない:',none)
print(R[R.kind=='通算'][['rule','cand','scope','races','hits','hit_rate','roi','roi_ex_top3','zero','d_hits','d_roi','d_roi_ex_top3','d_zero','box_changed']].to_string(index=False))
