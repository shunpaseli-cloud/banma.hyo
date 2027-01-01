"use strict";
(async () => {
    const { writeFile, shell } = globalThis.__stub;
    const p5 = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""作業2-5: B_feat_v4 のクラス判定を既存（banma_card_horse_score_experiment/build_dataset.py の parse_class）と同じにした B_feat_v5.pkl（v4 は残す）。
既存: 2歳・3歳を同じ系列 'Y'（A〜D を 1〜4、組番号/20 を足す）、4歳以上は 'G'（A1=1…C2=8＋組/20、オープン・選抜=0）。v3/v4 は 2歳/3歳を別系列にしていたため、年明けの3歳戦で前走（2歳戦）と比べられず NaN になっていた。また「C1-10」を -1 と読んでいた。
直す列: class_up, class_down, wet_x_class_up（≤3歳のEX7）、class_change, class_unknown_or_switch（≥4歳のF1）。前走は「出走した最後のレース」（中止も含む）、同日のレースは使わない。"""
import os,re,unicodedata,numpy as np,pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
F=pd.read_pickle(f'{OUT}/B_feat_v4.pkl'); A=pd.read_pickle(f'{OUT}/A_horses.pkl'); R=pd.read_pickle(f'{OUT}/A_races.pkl').set_index('rid')
N=lambda s: unicodedata.normalize('NFKC', s or '')
LAD={'A1':1,'A2':2,'B1':3,'B2':4,'B3':5,'B4':6,'C1':7,'C2':8}
def parse_class(name):
    n=N(name).replace(' ','').replace('\\u3000','')
    ms=list(re.finditer(r'([23])歳([A-D])(?:-(\\d+))?', n)); m=ms[-1] if ms else None
    if m: return ('Y', 'ABCD'.index(m.group(2))+1 + (int(m.group(3))/20 if m.group(3) else 0.0))
    ms=list(re.finditer(r'([ABC][12]|B[34])(?:-(\\d+))?', n)); m=ms[-1] if ms else None
    if m: return ('G', LAD[m.group(1)] + (int(m.group(2))/20 if m.group(2) else 0.0))
    if 'オープン' in n: return ('G', 0.0)
    if '選抜' in n: return (('Y',0.5) if '2歳選抜' in n else ('G',0.0))
    if n.endswith('2歳新馬'): return ('Y', 5.0)
    return (None, None)
PC={r:parse_class(n) for r,n in zip(R.index,R.name.fillna(''))}
A=A[A.starter].copy(); A['date']=A.rid.map(R.date)
last={}; res={}
for d,g in A.sort_values(['date','rid']).groupby('date',sort=True):
    for r,k,u in zip(g.rid,g.key,g.umaban):
        ct,cv=PC[r]; p=last.get(k)
        if p and ct and p[0]==ct and cv is not None and p[1] is not None:
            res[(r,int(u))]=(float(cv<p[1]),float(cv>p[1]),cv-p[1],0.0)
        else:
            res[(r,int(u))]=(np.nan,np.nan,0.0,1.0)
    for r,k in zip(g.rid,g.key): last[k]=PC[r]
V=np.array([res.get((r,int(u)),(np.nan,np.nan,0.0,1.0)) for r,u in zip(F.rid,F.umaban)],float)
F5=F.copy(); F5['class_up']=V[:,0]; F5['class_down']=V[:,1]; F5['class_change']=V[:,2]; F5['class_unknown_or_switch']=V[:,3]
F5['wet_x_class_up']=np.where(np.isnan(V[:,0]),np.nan,((F5.est_moist.values>=1.8)&(V[:,0]==1.0)).astype(float))
print('class_up NaN率',round(np.isnan(V[:,0]).mean(),3),'旧',round(F.class_up.isna().mean(),3))
F5.to_pickle(f'{OUT}/B_feat_v5.pkl')
`;
    await writeFile({ path: O + "/stageB_patch_v5.py", contents: p5 });
    const part3 = (head + tail).replace("B_feat_v4.pkl", "B_feat_v5.pkl").replace("ablation_part2_progress.csv", "ablation_part3_progress.csv").replace("ablation_part2.csv", "ablation_part3.csv").replace("作業2-4（part1_v2 の写し、特徴を B_feat_v4 に替えて定義差3点の効き目を測る）", "作業2-6（part2 の写し、特徴を B_feat_v5＝クラス判定も既存に合わせた版に替える）");
    await writeFile({ path: O + "/v3_ablation_part3.py", contents: part3 });
    const c4 = (await (await import("bot/box")).read({ path: O + "/stageC_scores_v4.py", limit: 500 })).content;
    const c5 = c4.split("B_feat_v3.pkl").join("B_feat_v5.pkl").split("_v4.").join("_v5.").replace('"""', '"""段階C v5（v4 の写し。入力を B_feat_v5＝jockey_count・性別セン・is_grade・クラス判定を既存定義に合わせた特徴に替えただけ。v4出力は残す）\n');
    await writeFile({ path: O + "/stageC_scores_v5.py", contents: c5 });
    const r = await shell({ command: `cd ${O} && export PYTHONDONTWRITEBYTECODE=1 && python3 stageB_patch_v5.py 2>&1|tail -3 && (python3 stageC_scores_v5.py > stageC_v5.log 2>&1 &) && python3 v3_ablation_part3.py > v3/ablation_part3.log 2>&1; tail -7 v3/ablation_part3.log; sleep 5; tail -3 stageC_v5.log`, block_until_ms: 780000 });
    console.log(r.stdout.slice(-4000), r.stderr.slice(-1000));
})().catch(e => { console.error("CELLERR", e && e.message); });
