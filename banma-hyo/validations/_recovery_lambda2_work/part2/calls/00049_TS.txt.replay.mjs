"use strict";
(async () => {
    const shadow = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""雨帯×slow×4頭BOX 固定ルールの影の記録用スクリプト（読み取り専用入力、出力は --out のCSVと標準出力だけ）。

入力:
  --date YYYY-MM-DD          対象日
  --scores CSV               本番 H_prev_all3 のスコア。列: race_id(またはrid), umaban, score, [in_box], [pred_rank], [name]
                             （shadow_records/.../horse_scores.csv と同じ形式）。in_box が無ければスコア上位3頭をBOXとみなす。
  --card JSON                その日の出走表（banma-racecard-v1、racecards/racecard_YYYY-MM-DD.json）。馬名と取消の確認に使う。省略時は --scores の name 列。
  --moisture 値              発走前の水分予測（%）。省略時は --band-prevday の days[date].yhat を使う。
  --band-prevday JSON        band_prevday.json（既定: results_20261228_21/repo/frontend/src/data/band_prevday.json）
  --version hist|orig        hist=2019〜2022年走歴で補う版、orig=補わない版
  --extra-results CSV ...    12月21日より後の確定成績を足す（列: rid,date,layer,umaban,name,[horse_key],time_sec,moisture,sled,status）
  --out CSV                  出力先（既存ファイルがあれば書かずに終了）
処理:
  1) 対象日より前の走歴だけを使い、走破タイム ~ 水分 + 水分^2 + 橇重量 + 層ダミー を月ごとに拡大窓で推定（各月初日より前のデータのみ、
     最初の月は日ごと）し、補正タイム = 実タイム − 予測 を作る（12月28日 build_time_features.py と同じ定義）。
  2) 各出走馬の近3走（対象日より前、タイムあり）から z_time_w3（加重0.5/0.3/0.2）と z_time_best3（最小）を作り、
     欠測はレース内中央値、レース内で符号反転z化。
  3) slow = −（BOX 3頭のz平均）。発走前水分が frozen_rule.json の帯に入り、slow ≥ 閾値なら、BOX外でスコア最上位の馬を4頭目に足す。
"""
import argparse, json, os, sys, numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
HERE=os.path.dirname(os.path.abspath(__file__))
ENR=f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl'
HIST='/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv'
BANDPREV='/home/workdir/banma-hyo/results_20261228_21/repo/frontend/src/data/band_prevday.json'
LAYERS=['≤3歳','≥4歳平場','重賞']

def load_history(version, extra):
    H=pd.read_pickle(ENR)
    z=H[['rid','date','layer','umaban','horse','horse_key','status','time_sec','moisture','sled']].copy()
    z['ok']=z.time_sec.notna()&z.status.isin(['finished'])
    parts=[]
    if version=='hist':
        A=pd.read_csv(HIST); A=A[A.date<'2023-01-01'].copy()
        g=A.groupby('rid'); grade=g.pre_race_name.first().fillna('').str.match(r'^第[０-９0-9]+回'); maxage=g.pre_age.max()
        lay=dict(zip(grade.index,np.where(grade,'重賞',np.where(maxage<=3,'≤3歳','≥4歳平場'))))
        parts.append(pd.DataFrame(dict(rid=A.rid,date=A.date,layer=A.rid.map(lay),umaban=A.umaban,horse=A.horse,
            horse_key=A.horse_key.str.replace('_','|',n=1,regex=False),status=np.where(A.post_time_sec.notna(),'finished','other'),
            time_sec=A.post_time_sec,moisture=A.post_moisture_pct,sled=A.pre_sled_kg,ok=A.post_time_sec.notna())))
    parts.append(z)
    for p in extra or []:
        E=pd.read_csv(p)
        if 'horse' not in E and 'name' in E: E['horse']=E['name']
        if 'horse_key' not in E: E['horse_key']=None
        E['ok']=E.time_sec.notna()&(E.status.fillna('finished')=='finished')
        parts.append(E[['rid','date','layer','umaban','horse','horse_key','status','time_sec','moisture','sled','ok']])
    z=pd.concat(parts,ignore_index=True)
    # horse_key が無い行（追加成績）は、同名で最も新しい既知キーを使う
    known=z[z.horse_key.notna()].sort_values('date').groupby('horse').horse_key.last()
    z['horse_key']=z.horse_key.fillna(z.horse.map(known)).fillna(z.horse)
    z['umaban']=z.umaban.astype(int); z['month']=z.date.str[:7]
    return z

def design(df,fill):
    m=df.moisture.fillna(fill['m']).values.astype(float); s=df.sled.fillna(fill['s']).values.astype(float)
    return np.c_[tuple([np.ones(len(df)),m,m**2,s]+[(df.layer==L).values.astype(float) for L in LAYERS[1:]])]

def adjusted(z):
    ok=z.ok.values; z=z.copy(); z['adj_time']=np.nan; first=z.month.min()
    for mth,gm in z.groupby('month',sort=True):
        groups=[(d,gd) for d,gd in gm.groupby('date',sort=True)] if mth==first else [(mth+'-01',gm)]
        for d,gd in groups:
            tr=z[ok&(z.date<d)&z.moisture.notna()&z.sled.notna()]
            if len(tr)<60: z.loc[gd.index,'adj_time']=z.loc[gd.index,'time_sec']; continue
            fill=dict(m=tr.moisture.mean(),s=tr.sled.mean())
            coef,*_=np.linalg.lstsq(design(tr,fill),tr.time_sec.values,rcond=None)
            z.loc[gd.index,'adj_time']=z.loc[gd.index,'time_sec'].values-design(z.loc[gd.index],fill)@coef
    z.loc[~ok,'adj_time']=np.nan
    return z

def horse_feats(z,keys,date):
    past=z[(z.date<date)&z.horse_key.isin(keys)&z.adj_time.notna()].sort_values(['date','rid'])
    out={}
    for k,g in past.groupby('horse_key'):
        a=g.adj_time.values[-3:][::-1]; w=np.array([0.5,0.3,0.2][:len(a)]); w=w/w.sum()
        out[k]=(float(np.sum(w*a)),float(a.min()))
    return out

def zscore(vals):
    v=pd.Series(vals,dtype=float); v=v.fillna(v.median())
    if v.isna().all(): return np.zeros(len(v))
    raw=-v; sd=raw.std()
    return ((raw-raw.mean())/sd).values if sd>1e-9 else np.zeros(len(v))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--date',required=True); ap.add_argument('--scores',required=True); ap.add_argument('--card')
    ap.add_argument('--moisture',type=float); ap.add_argument('--band-prevday',default=BANDPREV)
    ap.add_argument('--version',choices=['hist','orig'],default='hist'); ap.add_argument('--extra-results',nargs='*')
    ap.add_argument('--rule',default=f'{HERE}/frozen_rule.json'); ap.add_argument('--out')
    a=ap.parse_args()
    rule=json.load(open(a.rule))['versions'][a.version]
    feat=rule['feature']; thr=float(rule['threshold']); bd=rule['boundary']
    moist=a.moisture
    if moist is None:
        days=json.load(open(a.band_prevday))['days']
        if a.date not in days: sys.exit(f'{a.date} の発走前水分予測が band_prevday に無い。--moisture で渡すこと')
        moist=float(days[a.date]['yhat'])
    inband=(1.8<=moist<3.0) if bd=='雨1.8-2.9' else (moist>=1.8)
    S=pd.read_csv(a.scores); S=S.rename(columns={'race_id':'rid'})
    if 'date' in S: S=S[S.date==a.date]
    else: S=S[S.rid.str[:8]==a.date.replace('-','')]
    S['umaban']=S.umaban.astype(int)
    names={}
    if a.card:
        C=json.load(open(a.card))
        for r in C['races']:
            for e in r['entries']:
                if e.get('status') in ('取消','除外','scratched','cancelled'): continue
                names[(r['race_id'],int(e['umaban']))]=e['name']
    if 'name' in S: S['name']=[names.get((r,u),n) for r,u,n in zip(S.rid,S.umaban,S.name)]
    else: S['name']=[names.get((r,u)) for r,u in zip(S.rid,S.umaban)]
    if a.card: S=S[[ (r,u) in names for r,u in zip(S.rid,S.umaban)]]
    z=load_history(a.version,a.extra_results); z=z[z.date<a.date]
    z=adjusted(z)
    key_of=z.sort_values('date').groupby('horse').horse_key.last().to_dict()
    S['horse_key']=S.name.map(key_of)
    F=horse_feats(z,set(S.horse_key.dropna()),a.date)
    rows=[]
    for rid,g in S.groupby('rid',sort=True):
        g=g.copy()
        if 'in_box' in g and g.in_box.notna().all(): box=set(g.umaban[g.in_box.astype(int)==1])
        else: box=set(g.sort_values(['score','umaban'],ascending=[False,True]).umaban[:3])
        col=0 if feat=='z_time_w3' else 1
        g['z']=zscore([F[k][col] if k in F else np.nan for k in g.horse_key])
        inb=g.umaban.isin(box).values
        slow=-float(g.z.values[inb].mean())
        out=g[~inb].sort_values(['score','umaban'],ascending=[False,True])
        add=bool(inband and slow>=thr and len(out))
        rows.append(dict(date=a.date,rid=rid,version=a.version,moisture_prerace=moist,in_band=inband,feature=feat,slow=round(slow,6),threshold=thr,
                         box='-'.join(map(str,sorted(box))),add4=int(add),add_umaban=int(out.umaban.iloc[0]) if add else None,add_name=out.name.iloc[0] if add else None))
    R=pd.DataFrame(rows)
    if a.out:
        if os.path.exists(a.out): sys.exit(f'{a.out} は既にある。上書きしない')
        R.to_csv(a.out,index=False,encoding='utf-8-sig')
    hit=R[R.add4==1]
    print(f'# {a.date} version={a.version} 発走前水分={moist} 帯内={inband} 閾値={thr:.4f} 4頭目を足すレース={len(hit)}')
    print(hit[['rid','add_umaban','add_name','slow','box']].to_csv(index=False) if len(hit) else '（なし）')

if __name__=='__main__': main()
`;
    await writeFile({ path: O + "/shadow_rule.py", contents: shadow });
    // verification helper
    const vh = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""shadow_rule.py の照合。基準スコア（_baseline_horse_scores.csv と baseline BOX）を本番 horse_scores.csv 形式に書き出し、
racecard がある日を中心に shadow_rule.py を実行して、eval_run_1/added_races.csv と照合する。出力は verify/ 以下。"""
import os, subprocess, json, pandas as pd, numpy as np
V='/home/workdir/banma-hyo/validations'; O=f'{V}/rain_slow_4box_fixed_20270101_lambda2'; VD=f'{O}/verify'; os.makedirs(VD,exist_ok=True)
CARDS='/home/workdir/banma-hyo/results_20261228_21/repo/frontend/src/data/racecards'
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
H=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')[['rid','umaban','horse']]
H['umaban']=H.umaban.astype(int)
box=dict(zip(B.rid,B.box.map(lambda s:set(int(x) for x in s.split('-')))))
BH['umaban']=BH.umaban.astype(int); BH=BH.merge(H,on=['rid','umaban'],how='left')
BH['in_box']=[int(u in box[r]) for r,u in zip(BH.rid,BH.umaban)]
BH['date']=BH.rid.str[:4]+'-'+BH.rid.str[4:6]+'-'+BH.rid.str[6:8]
S=BH.rename(columns={'rid':'race_id','horse':'name'})[['race_id','date','umaban','name','score','in_box']]
sp=f'{VD}/baseline_scores_as_horse_scores.csv'
if not os.path.exists(sp): S.to_csv(sp,index=False,encoding='utf-8-sig')
moist=RD.groupby('date').prerace_moist.first()
A=pd.read_csv(f'{O}/eval_run_1/added_races.csv')
card_dates=sorted(f[10:20] for f in os.listdir(CARDS))
extra=['2024-01-04','2024-06-15','2025-03-02','2025-10-19']  # 出走表JSONが無い過去日（scores の name 列で代用）
res=[]
for ver in ['hist','orig']:
    fl=A[A.ver==ver]
    dates=card_dates+sorted(set(extra)|set(fl.date[fl.date<'2026-11-01'].unique()[:3]))
    for d in dates:
        if pd.isna(moist.get(d)): continue
        out=f'{VD}/shadow_{ver}_{d}.csv'
        cmd=['python3',f'{O}/shadow_rule.py','--date',d,'--scores',sp,'--moisture',str(moist[d]),'--version',ver]
        cp=f'{CARDS}/racecard_{d}.json'
        if os.path.exists(cp): cmd+=['--card',cp]
        if not os.path.exists(out): cmd+=['--out',out]
        p=subprocess.run(cmd,capture_output=True,text=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
        if p.returncode!=0: res.append(dict(ver=ver,date=d,error=p.stderr[-300:])); continue
        R=pd.read_csv(out)
        got=set(zip(R.rid[R.add4==1],R.add_umaban[R.add4==1].astype(int)))
        exp=set(zip(fl.rid[fl.date==d],fl.add_umaban[fl.date==d].astype(int)))
        res.append(dict(ver=ver,date=d,moisture=moist[d],card=os.path.exists(cp),races=len(R),expected=len(exp),got=len(got),match=got==exp,
                        missing=';'.join(f'{r}:{u}' for r,u in sorted(exp-got)),extra=';'.join(f'{r}:{u}' for r,u in sorted(got-exp))))
        print(res[-1],flush=True)
pd.DataFrame(res).to_csv(f'{VD}/verify_summary.csv',index=False,encoding='utf-8-sig')
`;
    await writeFile({ path: O + "/verify_shadow.py", contents: vh });
    const r9 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 verify_shadow.py 2>&1 | tail -60`, block_until_ms: 770000 });
    console.log(r9.stdout.slice(-6000));
})().catch(e => { console.error("CELLERR", e && e.message); });
