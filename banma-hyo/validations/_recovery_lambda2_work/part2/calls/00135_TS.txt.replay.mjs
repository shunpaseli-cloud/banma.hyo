"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const f = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階F: frozen_rule_2019_2023.json の選択を2024年1月1日〜2026年12月21日（既存 H_prev_all3）に1回だけ当てる。eval_run_1/ があれば止まる。
参考として、感度（2020〜2022年で選んだもの）と前回（2023年だけで選んだ dnf+jockey 0.2）も同じ期間で並べる。"""
import os, sys, json, pickle
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common_ef import *
D=f'{OUT}/eval_run_1'
if os.path.exists(D): raise SystemExit('eval_run_1 は既にある。やり直さない')
os.makedirs(D)
rule=json.load(open(f'{OUT}/frozen_rule_2019_2023.json'))
races=pickle.load(open(f'{OUT}/E_races_feat.pkl','rb'))
dates=np.array([rc['date'] for rc in races]); layer=np.array([rc['layer'] for rc in races]); band=np.array([rc['band'] for rc in races])
base=[outcome(rc,rc['s']) for rc in races]
ev=(dates>='2024-01-01')&(dates<='2026-12-21')
res={}
for name,v in rule['chosen'].items():
    if v is None: res[name]={}; continue
    if 'feature_set' in v: res[name]=run_bonus(races,v['feature_set'],v['w'],ev)
    else:
        models={L:(np.array(m[0]),np.array(m[1]),np.array(m[2])) for L,m in v['models'].items()}
        res[name]=run_h2(races,models,v['delta_sd'],v['strength'],ev)
res['前回(2023年だけ)|dnf+jockey 0.2']=run_bonus(races,'dnf+jockey',0.2,ev)
rows=[]
for name,r in [('基準',{})]+list(res.items()):
    for scope,sm in [('全体',ev),('≤3歳',ev&(layer=='≤3歳')),('≥4歳平場',ev&(layer=='≥4歳平場')),('重賞',ev&(layer=='重賞'))]:
        sl=[('通算','全体',sm)]+[('年',y,sm&(np.char.startswith(dates.astype(str),y))) for y in ['2024','2025','2026']]+[('水分帯_発走前',b,sm&(band==b)) for b in ['乾<1.8','雨1.8-2.9','重≥3.0']]
        for kind,s,m in sl:
            idx=np.where(m)[0]; a=agg(races,r,base,idx); b=agg(races,{},base,idx)
            ch=sum(1 for i in idx if i in r and r[i][3]!=base[i][3])
            rows.append(dict(rule=name,scope=scope,kind=kind,slice=s,**a,d_hits=a.get('hits',0)-b.get('hits',0),d_roi=round(a.get('roi',0)-b.get('roi',0),2) if a['races'] else None,d_zero=a.get('zero',0)-b.get('zero',0),box_changed=ch))
R=pd.DataFrame(rows); R.to_csv(f'{D}/results.csv',index=False,encoding='utf-8-sig')
rl=[]
for i in np.where(ev)[0]:
    d=dict(rid=races[i]['rid'],date=dates[i],layer=layer[i],band=band[i],base_box=base[i][3],base_hit=base[i][0],base_pay=base[i][1])
    for name,r in res.items():
        o=r.get(i,base[i]); d[name+'|box']=o[3]; d[name+'|hit']=o[0]; d[name+'|pay']=o[1]
    rl.append(d)
pd.DataFrame(rl).to_csv(f'{D}/race_level.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',260); pd.set_option('display.max_rows',500)
print(R[R.scope.isin(['全体','≤3歳'])][['rule','scope','kind','slice','races','hits','hit_rate','roi','roi_ex_top3','zero','d_hits','d_roi','d_zero','box_changed']].to_string(index=False))
`;
    await writeFile({ path: O + "/evaluate_once_ef.py", contents: f });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 evaluate_once_ef.py > evaluate_once_ef.log 2>&1; grep -E "通算|^ *rule" evaluate_once_ef.log; tail -3 evaluate_once_ef.log | cut -c1-200`, block_until_ms: 780000 });
    console.log(r.stdout.slice(-9000));
})().catch(e => { console.error("CELLERR", e && e.message); });
