#!/usr/bin/env python3
"""H2 減点のみ 固定ルール（frozen_rule.json: lam=100、2023年で学習した係数）の影の記録用判定スクリプト。

本番の仕組みには組み込まない。入力はすべて読み取りだけ。出力は既定でこのフォルダの shadow_out/<YYYYMMDD>/s<強さ>/ だけ。
使い方は README_shadow.md を参照。

入力
  - 本番予想の保存一式（horses.csv, races.csv, manifest.json）: --prod-dir で指定。省略時は下の PROD_CANDIDATES を順に探す。
  - 2019〜2021年の走歴: a_history_2019_2022_v2.csv の2022年より前の行だけ（発走前に確定している過去走）。
  - frozen_rule.json（係数・lam・delta_sd_2023。変更しない）
使わない: 当日以降のレース結果、オッズ、人気、当日馬体重、当日の公式水分。
"""
import argparse, json, os, sys, hashlib, itertools, datetime
import numpy as np, pandas as pd

HERE=os.path.dirname(os.path.abspath(__file__))
RULE=os.path.join(HERE,'frozen_rule.json')
HIST='/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv'
SR='/home/workdir/banma-hyo/shadow_records'
PROD_CANDIDATES=[SR+'/prod/{d}', SR+'/prod_backfill_20261228_30/days/{d}/prod', SR+'/_dryrun/prod/{d}', SR+'/_dryrun/live_test_20270101/prod/{d}']
FORBIDDEN=[SR, '/home/workdir/banma-hyo/frontend', 'gh-pages', '/ghp', '/repo/']
MEMROBO='メムロボブサップ'
LAYERS=['≤3歳','≥4歳平場','重賞']

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()

# ---------- BOX（本番と同じ決め方: baseline_check.py の写し） ----------
_C={n:list(itertools.combinations(range(n),3)) for n in range(3,19)}
_P=list(itertools.permutations(range(3)))
def plbox(u,must=None):
    u=np.asarray(u,float); p=np.exp(u-u.max()); p/=p.sum(); best=None
    for c in _C[len(u)]:
        if must is not None and must not in c: continue
        t=0.0
        for a,b,cc in _P:
            i,j,k=c[a],c[b],c[cc]
            t+=p[i]*p[j]/max(1-p[i],1e-12)*p[k]/max(1-p[i]-p[j],1e-12)
        if best is None or t>best[0]: best=(t,c)
    return best[1]
def topbox(s,u,must=None):
    order=sorted(range(len(s)),key=lambda k:(-s[k],u[k]))
    if must is not None: order=[must]+[k for k in order if k!=must]
    return tuple(sorted(order[:3]))
def box_of(method,s,u,must):
    return tuple(sorted(plbox(s,must))) if method=='pl' else topbox(s,u,must)
def fmt(u,idx): return '-'.join(str(int(x)) for x in sorted(u[list(idx)]))

# ---------- H2 特徴（2019〜2021年走歴のみ） ----------
def load_history():
    a=pd.read_csv(HIST,low_memory=False,usecols=['date','horse','horse_key','birth_date','post_finish','post_time_sec'])
    a=a[a.date.astype(str)<'2022'].copy()
    assert a.date.astype(str).max()<='2021-12-31'
    g=a.groupby('horse_key')
    f=pd.DataFrame(dict(h19_starts=g.size(),
        h19_top3_rate=g.apply(lambda x:(x.post_finish[x.post_finish.notna()]<=3).mean() if x.post_finish.notna().any() else np.nan),
        h19_best_time=g.apply(lambda x:x.loc[x.post_finish.notna(),'post_time_sec'].min() if x.loc[x.post_finish.notna(),'post_time_sec'].notna().any() else np.nan)))
    names=a.drop_duplicates('horse_key')[['horse','horse_key','birth_date']]
    return f,names

def attach_h2(H,race_year,feat,names):
    """馬名で2019〜2021年走歴の horse_key を引く。同名が複数なら 生年=開催年−年齢 で絞る。"""
    keys=[];how=[]
    byname={n:g for n,g in names.groupby('horse')}
    for nm,age in zip(H.name,H.age):
        g=byname.get(nm)
        if g is None: keys.append(None); how.append('no_2019_2021_history'); continue
        if len(g)>1:
            by=race_year-int(age)
            g2=g[g.birth_date.astype(str).str[:4].astype(int)==by]
            if len(g2)==1: keys.append(g2.horse_key.iloc[0]); how.append('name+birthyear'); continue
            keys.append(None); how.append('ambiguous_name'); continue
        by=str(g.birth_date.iloc[0])[:4]
        if not pd.isna(age) and int(by)!=race_year-int(age):
            keys.append(None); how.append('name_match_but_birthyear_mismatch'); continue
        keys.append(g.horse_key.iloc[0]); how.append('name')
    H=H.copy(); H['horse_key']=keys; H['h2_match']=how
    for c in ['h19_starts','h19_top3_rate','h19_best_time']:
        H[c]=[feat.at[k,c] if k is not None else (0 if c=='h19_starts' else np.nan) for k in keys]
    return H

def race_z(s,grp):
    s=pd.Series(s,dtype=float); g=s.groupby(grp.values)
    mu=g.transform('mean'); sd=g.transform('std')
    return ((s-mu)/sd).where(sd>1e-12,0.0).to_numpy(float)

def penalties(H,rule,strength):
    """H: rid, layer, score(本番), H2特徴。戻り値: zb, delta_raw, penalty(≤0)"""
    rid=H.race_id.reset_index(drop=True)
    sc=H.box_score.to_numpy(float); zb=np.zeros(len(H))
    for r,ix in rid.groupby(rid).groups.items():
        ix=np.array(list(ix)); s=sc[ix]; sd=s.std(); zb[ix]=(s-s.mean())/sd if sd>1e-12 else 0.0
    Z={c:race_z(H[c].to_numpy(float),rid) for c in ['h19_starts','h19_top3_rate','h19_best_time']}
    cols=[]
    for f in rule['features']:
        cols.append(np.isnan(Z[f[:-5]]).astype(float) if f.endswith('_miss') else np.nan_to_num(Z[f]))
    X=np.column_stack([zb]+cols)
    d=np.zeros(len(H)); lay=H.layer.to_numpy()
    for L in LAYERS:
        t=lay==L
        if not t.any(): continue
        m=rule['models'][L]; mu,sd,b=map(np.array,(m['x_mean'],m['x_sd'],m['coef']))
        X0=X[t].copy(); X0[:,1:]=0
        d[t]=((X[t]-mu)/sd)@b[1:]-((X0-mu)/sd)@b[1:]
    pen=np.minimum(d/rule['delta_sd_2023']*strength,0.0)
    return zb,d,pen

def load_prod(prod):
    """本番の保存一式から、BOXを決めているスコアを馬ごとに取り出す（読み取りだけ）。
    age4_elo: selection_meta.age4_elo_box.scores[].u を PL で3頭（本番と同じ）
    graded5_card_combined: selection_meta.graded_box.scores[].combined の上位3頭（メムロボ強制あり）
    それ以外（y_signals など）: predictions[].score の上位3頭"""
    R=pd.read_csv(os.path.join(prod,'races.csv')); Hc=pd.read_csv(os.path.join(prod,'horses.csv'))
    rows=json.load(open(os.path.join(prod,'rows.json')))['rows']
    man=json.load(open(os.path.join(prod,'manifest.json'))) if os.path.exists(os.path.join(prod,'manifest.json')) else {}
    lay=R.set_index('race_id').layer.to_dict(); pbox=R.set_index('race_id').box.astype(str).to_dict()
    recs=[]
    for e in rows:
        m=e['selection_meta']; rid=e['race_id']; bm=m.get('box_method')
        sc={int(p['horse_id'].split('-')[-1]):p['score'] for p in e['predictions']}; src='predictions.score'; rule_='top'
        forced=bool(m.get('memrobo_axis'))
        if bm=='age4_elo' and m.get('age4_elo_box'):
            sc={int(x['umaban']):x['u'] for x in m['age4_elo_box']['scores']}; src='age4_elo_box.u'; rule_='pl'
        elif bm=='graded5_card_combined' and m.get('graded_box'):
            sc={int(x['umaban']):x['combined'] for x in m['graded_box']['scores']}; src='graded_box.combined'
            forced=forced or bool(m['graded_box'].get('memrobo_forced'))
        for uma,v in sc.items():
            recs.append(dict(race_id=rid,umaban=uma,box_score=float(v),score_source=src,box_rule=rule_,prod_box_method=bm,mem_forced=forced,layer=lay[rid],prod_box=pbox[rid]))
    H=pd.DataFrame(recs).merge(Hc[['race_id','umaban','name','age']],on=['race_id','umaban'],how='left')
    H['must']=H.mem_forced & (H.name==MEMROBO)
    return H.sort_values(['race_id','umaban']).reset_index(drop=True),man

def find_prod(date8,explicit):
    if explicit: return explicit
    for p in PROD_CANDIDATES:
        q=p.format(d=date8)
        if all(os.path.exists(os.path.join(q,x)) for x in ('horses.csv','races.csv','rows.json')): return q
    return None

def safe_out(path,explicit):
    ap=os.path.abspath(path)
    for f in FORBIDDEN:
        if ap.startswith(f) or f in ap: sys.exit(f'出力先を拒否: {ap}（shadow_records・本番・gh-pages には書かない）')
    if not ap.startswith(HERE+os.sep) and not explicit:
        sys.exit(f'出力先を拒否: {ap}（既定ではこのフォルダの中だけ。外に出すときは --out を明示）')
    return ap

def main():
    ap=argparse.ArgumentParser(description='H2 減点のみ 固定ルールの影の記録（本番には組み込まない）')
    ap.add_argument('date',help='開催日 YYYY-MM-DD または YYYYMMDD')
    ap.add_argument('--strength',type=float,default=0.5,choices=[0.5,0.25,0.0],help='強さ。0.5=固定ルール（既定）、0.25=事後参考の別シャドー、0=本番再現の確認用')
    ap.add_argument('--prod-dir',default=None,help='本番予想の保存フォルダ（horses.csv/races.csv）。省略時は既知の場所を探す')
    ap.add_argument('--out',default=None,help='出力の親フォルダ。既定はこのフォルダの shadow_out/')
    a=ap.parse_args()
    d8=a.date.replace('-',''); d10=f'{d8[:4]}-{d8[4:6]}-{d8[6:]}'
    rule=json.load(open(RULE)); assert rule['lam']==100.0
    prod=find_prod(d8,a.prod_dir)
    if prod is None:
        print(json.dumps(dict(date=d10,status='missing_input',searched=[p.format(d=d8) for p in PROD_CANDIDATES]),ensure_ascii=False)); sys.exit(2)
    base=safe_out(a.out if a.out else os.path.join(HERE,'shadow_out'), a.out is not None)
    od=os.path.join(base,d8,f's{a.strength:g}')
    if os.path.exists(od) and os.listdir(od): sys.exit(f'出力先に既にファイルがある: {od}（上書きしない）')
    H,man=load_prod(prod)
    feat,names=load_history()
    H=attach_h2(H,int(d8[:4]),feat,names)
    zb,dr,pen=penalties(H,rule,a.strength)
    H['zb']=zb; H['delta_raw']=dr; H['penalty']=pen; H['adj']=zb+pen
    out=[]
    for rid,g in H.groupby('race_id',sort=True):
        u=g.umaban.to_numpy(int); s0=g.zb.to_numpy(); s1=g.adj.to_numpy()
        mi=np.where(g.must.to_numpy())[0]; must=int(mi[0]) if len(mi) else None
        pb=str(g.prod_box.iloc[0]); method=g.box_rule.iloc[0]
        rep=fmt(u,box_of(method,s0,u,must))==pb
        nb=fmt(u,box_of(method,s1,u,must))
        out.append(dict(race_id=rid,date=d10,layer=g.layer.iloc[0],prod_box_method=g.prod_box_method.iloc[0],box_rule=method,score_source=g.score_source.iloc[0],
            prod_box=pb,reproduced_at_s0=int(rep),shadow_box=nb,changed=int(nb!=pb),
            penalized_horses=int((g.penalty<0).sum()),h2_matched=int(g.horse_key.notna().sum()),field=len(g),
            note='' if rep else '補正0でも本番BOXを再現できない（参考値）',strength=a.strength,lam=rule['lam']))
    O=pd.DataFrame(out)
    os.makedirs(od,exist_ok=True)
    O.to_csv(os.path.join(od,'boxes.csv'),index=False)
    H[['race_id','umaban','name','age','layer','box_score','score_source','zb','horse_key','h2_match','h19_starts','h19_top3_rate','h19_best_time','delta_raw','penalty','adj']].to_csv(os.path.join(od,'horses.csv'),index=False)
    meta=dict(kind='h2_penalty_only_shadow',date=d10,strength=a.strength,lam=rule['lam'],frozen_rule_sha256=sha(RULE),frozen_at=rule['frozen_at'],
        prod_dir=prod,prod_mode=man.get('mode'),prod_saved_at=man.get('saved_at'),prod_information_cutoff=man.get('information_cutoff'),
        prod_files_sha256={f:sha(os.path.join(prod,f)) for f in ['horses.csv','races.csv','rows.json']},history=HIST,history_sha256=sha(HIST),history_cutoff='2021-12-31',
        generated_at=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),races=len(O),changed=int(O.changed.sum()),
        not_reproduced=int((O.reproduced_at_s0==0).sum()),production_touched=False)
    json.dump(dict(meta=meta,races=out),open(os.path.join(od,'boxes.json'),'w'),ensure_ascii=False,indent=1,default=str)
    print(json.dumps(dict(date=d10,strength=a.strength,status='ok',out=od,races=len(O),changed=int(O.changed.sum()),not_reproduced=meta['not_reproduced'],prod_dir=prod,prod_mode=man.get('mode')),ensure_ascii=False))

if __name__=='__main__': main()
