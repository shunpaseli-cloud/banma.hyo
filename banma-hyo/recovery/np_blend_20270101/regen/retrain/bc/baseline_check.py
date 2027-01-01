#!/usr/bin/env python3
"""Baseline reproduction of the current production replay (6,979R) from replay_horse_scores.csv. Read-only inputs."""
import json, itertools
import numpy as np, pandas as pd
V='/workspace/banma-hyo/validations'
REPLAY='/workspace/banma-hyo/recovery/np_blend_20270101/regen/replay/replay_horse_scores.csv'
RIDES='/workspace/banma-hyo/recovery/np_blend_20270101/regen/rides_dec28_patched/horse_rides_dataset.csv'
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
