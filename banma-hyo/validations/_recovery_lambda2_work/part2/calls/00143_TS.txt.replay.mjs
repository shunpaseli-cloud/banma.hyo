"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const S = O + "/h2_lam1_shadow";
    const cmp = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(1) 自己テスト: 2026年の既存基準レースで、shadow_rule.penalties（馬単位）と評価時の common_ef.run_h2 が同じ補正を出すか。
(2) Grok Bot 版（強さ0.5）との出力差の一覧（読むだけ）。"""
import os, sys, json, pickle
import numpy as np, pandas as pd
H=os.path.dirname(os.path.abspath(__file__)); P=os.path.dirname(H)
sys.path.insert(0,P); sys.path.insert(0,H)
import common_ef as CE, shadow_rule as SRm
rule=json.load(open(os.path.join(H,'frozen_rule_lam1.json')))
races=pickle.load(open(f'{P}/E_races_feat.pkl','rb'))
rows=[]
for rc in races:
    if not rc['date'].startswith('2026'): continue
    for j,u in enumerate(rc['u']):
        h=rc['H2'][j]
        rows.append(dict(race_id=rc['rid'],layer=rc['layer'],box_score=rc['s'][j],zb_ref=rc['zb'][j],k=j))
T=pd.DataFrame(rows)
# H2 の生の値は E_races_feat に z でしか残っていないので、z を「生の値」として渡す（レース内zは線形変換に不変、欠損も保存される）
Zs=np.vstack([rc['H2'] for rc in races if rc['date'].startswith('2026')])
T['h19_starts']=Zs[:,0]; T['h19_top3_rate']=Zs[:,1]; T['h19_best_time']=Zs[:,2]
zb,d,pen=SRm.penalties(T,rule,0.5)
ref=[]
models={L:(np.array(m['x_mean']),np.array(m['x_sd']),np.array(m['coef'])) for L,m in rule['models'].items()}
for rc in races:
    if not rc['date'].startswith('2026'): continue
    Hh=rc['H2']; miss=np.isnan(Hh).astype(float); X=np.column_stack([rc['zb'],np.nan_to_num(Hh),miss[:,1],miss[:,2]])
    dd=CE.h2_delta_rows(X,np.array([rc['layer']]*len(X)),models); ref.append(np.minimum(dd/rule['delta_sd_2023']*0.5,0))
ref=np.concatenate(ref)
st=dict(horses=len(T),max_abs_diff_penalty=float(np.abs(pen-ref).max()),max_abs_diff_zb=float(np.abs(zb-T.zb_ref).max()),penalized=int((pen<0).sum()))
print('selftest',st); json.dump(st,open(os.path.join(H,'selftest_lam1.json'),'w'),ensure_ascii=False,indent=1)
# (2) Grok Bot 版との差
G='/home/workdir/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/shadow_out'
out=[];horses=[]
for d in ['20261228','20261229','20261230','20270102']:
    a=pd.read_csv(f'{H}/shadow_out/{d}/s0.5/boxes.csv'); b=pd.read_csv(f'{G}/{d}/s0.5/boxes.csv')
    ha=pd.read_csv(f'{H}/shadow_out/{d}/s0.5/horses.csv'); hb=pd.read_csv(f'{G}/{d}/s0.5/horses.csv')
    m=a.merge(b[['race_id','shadow_box','changed','penalized_horses']],on='race_id',suffixes=('_lam1','_grok'))
    for r in m.itertuples():
        if r.changed_lam1 or r.changed_grok or r.penalized_horses_lam1 or r.penalized_horses_grok:
            out.append(dict(date=d,race_id=r.race_id,layer=r.layer,prod_box=r.prod_box,lam1_box=r.shadow_box_lam1,grok_box=r.shadow_box_grok,lam1_changed=r.changed_lam1,grok_changed=r.changed_grok,lam1_penalized=r.penalized_horses_lam1,grok_penalized=r.penalized_horses_grok))
    hm=ha.merge(hb[['race_id','umaban','penalty']],on=['race_id','umaban'],suffixes=('_lam1','_grok'))
    hm=hm[(hm.penalty_lam1<0)|(hm.penalty_grok<0)]
    for r in hm.itertuples(): horses.append(dict(date=d,race_id=r.race_id,umaban=r.umaban,name=r.name,layer=r.layer,h19_starts=r.h19_starts,penalty_lam1=round(r.penalty_lam1,4),penalty_grok=round(r.penalty_grok,4)))
D=pd.DataFrame(out); Hh=pd.DataFrame(horses)
D.to_csv(os.path.join(H,'diff_vs_grokbot_races.csv'),index=False,encoding='utf-8-sig'); Hh.to_csv(os.path.join(H,'diff_vs_grokbot_horses.csv'),index=False,encoding='utf-8-sig')
pd.set_option('display.width',250); print(D.to_string(index=False)); print(Hh.to_string(index=False))
`;
    await writeFile({ path: S + "/compare_and_selftest.py", contents: cmp });
    const r = await shell({ command: `cd ${S} && PYTHONDONTWRITEBYTECODE=1 python3 compare_and_selftest.py 2>&1 | tail -70`, block_until_ms: 600000 });
    console.log(r.stdout.slice(-8000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
