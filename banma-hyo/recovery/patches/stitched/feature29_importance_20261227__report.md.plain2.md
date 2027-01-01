#!/usr/bin/env python3
"""Baseline reproduction of the current production replay (6,979R) from replay_horse_scores.csv. Read-only inputs."""
import json, itertools
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
REPLAY=f'{V}/jockey_penalty_prod_20261227/replay_horse_scores.csv'
RIDES=f'{V}/jockey_weekly_2023_2026/horse_rides_dataset.csv'
LOWJ={'中山直樹','松本秀克','村上章'}
STAKE=600
_C={n:list(itertools.combinations(range(n),3)) for n in range(3,17)}
_P=list(itertools.permutations(range(3)))
def plbox(u, must=None):
    u=np.asarray(u,float); p=np.exp(u-u.max()); p/=p.sum(); best=None
    for c in _C[len(u)]:
        if must is not None and must not in c: continue
        t=0.0
        for a,b,cc in _P:
            i,j,k=c[a],c[b],c[cc]
            t+=p[i]*p[j]/max(1-p[i],1e-12)*p[k]/max(1-p[i]-p[j],1e-12)
        if best is None or t>best[0]: best=(t,c)
    return best[1]

def load_races():
    d=pd.read_csv(REPLAY,encoding='utf-8-sig')
    rides=pd.read_csv(RIDES,encoding='utf-8-sig')
    lay=rides.groupby('race_id').layer.first().to_dict()
    d['layer_report']=d.race_id.map(lay)
    d['jockey']=d.jockey.fillna('')
    races=[]
    for rid,g in d.groupby('race_id',sort=True):
        g=g.sort_values('umaban')
        pays=[(frozenset(c),y) for c,y in json.loads(g.pays.iloc[0])]
        races.append(dict(rid=rid,date=g.date.iloc[0],layer=g.layer_report.iloc[0],method=g.method.iloc[0],
            u=g.umaban.values.astype(int),s0=g.score.values.astype(float),mem=(g.mem.values==1),jockey=g.jockey.values,
            horse=g.horse.values,finish=g.finish.values.astype(float),pays=pays,source=g.source.iloc[0],
            saved_box=(json.loads(g.saved_box.iloc[0]) if isinstance(g.saved_box.iloc[0],str) else None)))
    assert len(races)==6979
    for rc in races:
        rc['sd']=float(np.std(rc['s0']))
        rc['lowj']=np.array([j in LOWJ for j in rc['jockey']]) & ~rc['mem']
        rc['mi']=int(np.where(rc['mem'])[0][0]) if rc['mem'].any() else None
        rc['paysets']=[c for c,y in rc['pays']]
        rc['top3set']=frozenset().union(*rc['paysets']) if rc['paysets'] else frozenset()
        rc['deadheat']=len(rc['paysets'])>1
    return races

def box_idx(rc,s):
    if rc['method']=='age4_pl':
        return tuple(sorted(plbox(s, rc['mi'])))
    order=sorted(range(len(rc['u'])), key=lambda k:(-s[k], rc['u'][k]))
    if rc['mi'] is not None:
        order=[rc['mi']]+[k for k in order if k!=rc['mi']]
    return tuple(sorted(order[:3]))

def outcome(rc,bidx):
    b=frozenset(int(rc['u'][k]) for k in bidx)
    hp=[y for c,y in rc['pays'] if c==b]
    hit=1 if hp else 0
    k=len(b & rc['top3set'])
    cat='的中' if hit else ('同着例外' if rc['deadheat'] else f'{k}頭絡み')
    return b,hit,sum(hp),cat

def evaluate(races, scores):
    rows=[]
    for rc,s in zip(races,scores):
        bidx=box_idx(rc,s)
        b,hit,pay,cat=outcome(rc,bidx)
        rows.append((rc['rid'],rc['date'],rc['layer'],'-'.join(map(str,sorted(b))),hit,pay,cat))
    return pd.DataFrame(rows,columns=['rid','date','layer','box','hit','pay','cat'])

def base_scores(races):
    return [rc['s0']-np.where(rc['lowj'],0.05*rc['sd'],0.0) if rc['layer']=='≤3歳' else rc['s0'] for rc in races]

def summary(D):
    out={}
    for pn,pm in {'all':D.date>='2023','train':D.date<='2025-12-31','test':D.date>='2026-01-01'}.items():
        for L in ['3層合計','≤3歳','≥4歳平場','重賞']:
            m=pm if L=='3層合計' else pm&(D.layer==L)
            n=int(m.sum())
            out[(pn,L)]=dict(races=n,hits=int(D.hit[m].sum()),zero=int((D.cat[m]=='0頭絡み').sum()),roi=round(D.pay[m].sum()/(n*STAKE)*100,2) if n else None)
    return out

if __name__=='__main__':
    races=load_races()
    B=evaluate(races, base_scores(races))
    S=summary(B)
    for k,v in S.items(): print(k,v)

# 29特徴量の寄与度ランキング（的中・回収率、時系列分離・リークなし）2026年12月27日

## 結論
[13,843 chars — full output in outputs[3] (this session; oldest evicted); filter/slice in code instead of printing raw payloads]
| 7 | top3_streak | 2. 片軸再現（的中のみ） | 2 | 2 | 2.57 (4.95) | 2.27 (1.55) | -0.45 | 1.81 | 0.59 (2.59) | 1.79 (3.36) | 6/0 | -0.33/-1.50 |  |  |

## 読み方の注意
- est_moist・field・race_no・is_grade は同一レース内で全馬同値のため、寄与を除いてもレース内の順位が変わらず、Δは厳密に0。モデル係数が0という意味ではない。
- sex_gelding は変動が小さく、わずかに負（除去すると的中が微増）。
- gate と umaban は的中への寄与が大きいが、2026年testの回収率では手法により符号が割れる（gate は A −2.72pt / B −1.26pt）。
- horse_prev_fin_mean は train で正、2026年testで負（A 回収率 −24.69pt）で符号が逆転。
- 特徴量間に相関（例: umaban と gate、body_weight と body_x_sled）があるため、1特徴量ずつの除去・シャッフルの寄与は互いに独立ではない。
- 回収率Δは高配当1件の影響を受けやすく、手法Bの回収率SDは test で数pt〜10pt超ある。

## 保護対象
- learned_model.json e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893
- learned_model_y_signals_p9.json 5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3
- learned_model_rain.json 470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b
- いずれも作業前後で一致。本番リポジトリ（proposal1_prod_20261227/repo）は HEAD 204e96e のまま、git status の内容も作業前後で同一。

## ファイル
- run_feature29_importance.py（手法A・B本体。最後に rank_feature29.py を実行）
- rank_feature29.py（ランキング・分類・sha256確認）
- feature29_ranking.csv（29特徴量1〜29位＋追加7信号）
- methodA_ablation_detail.csv / methodB_permutation_summary.csv / methodB_permutation_by_seed.csv / coverage_by_layer_method.csv