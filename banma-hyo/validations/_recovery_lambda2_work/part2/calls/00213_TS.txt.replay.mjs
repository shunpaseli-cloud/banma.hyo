"use strict";
(async () => {
    const { writeFile } = globalThis.__stub;
    const common = `# -*- coding: utf-8 -*-
"""段階4 共通: ≥4歳平場に効く案の選び直し。
選択期間の点数: 2020〜2022年 = 新しい v4 スコア（horse_scores_2019_2026_v4.csv）、2023年 = 既存 H_prev_all3。評価: 2024年1月1日〜2026年12月21日 = 既存 H_prev_all3。
BOX は baseline_check.box_idx（既存と同じ。≥4歳平場は PL 確率で3頭、メムロ強制）。案は ≥4歳平場のレースだけに当て、他の層は基準のまま。
調整はすべて「s + std(s)×(調整量)」の形（PLの効用の尺度を保つため。zb＝標準化スコアで PL を作り直すと、調整0でも BOX が変わるので使わない）。
案の族:
 F1 過去成績の加点（中止の少なさ・生産牧場・馬主・騎手の4つから1〜3個の組、レース内z）× w{0.05,0.1,0.15,0.2,0.3} = 75
 F2 H2減点（h2_penalty_frozen_20270101_grokbot と同じ特徴・リッジ。≥4歳平場の選択期間の行だけで学習）lam{1,10,100}×強さ{0.1,0.25,0.5,1.0} = 12
 F3 補正持ち時計（z_time_w3・z_time_best3・z_prev_margin）: 案A 予測4〜7位で z>τ に w(z−τ) 加点、案B 上位3頭で z<τ に w(τ−z) 減点（w{0.2,0.4,0.8,1.2}×τ{−0.5,0,0.5}）、P1 全馬 w·z（w4通り） = 3×(12+12+4) = 84
合計 171 候補（＋何もしない）。レースを見送る案は入れない。"""
import sys, json, itertools, pickle, os
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'; OUT=os.path.dirname(os.path.abspath(__file__)); SRC=V+'/baseline_backfill_2019_2022_lambda2'; DD='/home/workdir/banma-hyo/data_dig_lambda2/outputs'
sys.path.insert(0,f'{V}/feature29_importance_20261227')
import baseline_check as BC
BASE=['dnf','breeder','owner','jockey']
SETS=[c for k in (1,2,3) for c in itertools.combinations(BASE,k)]
F1=[('bonus','+'.join(s),w) for s in SETS for w in [0.05,0.1,0.15,0.2,0.3]]
F2=[('h2',l,s) for l in [1.0,10.0,100.0] for s in [0.1,0.25,0.5,1.0]]
TF=['z_time_w3','z_time_best3','z_prev_margin']
F3=[('timeA',f,(w,t)) for f in TF for w in [0.2,0.4,0.8,1.2] for t in [-0.5,0.0,0.5]]+[('timeB',f,(w,t)) for f in TF for w in [0.2,0.4,0.8,1.2] for t in [-0.5,0.0,0.5]]+[('timeP1',f,(w,0.0)) for f in TF for w in [0.2,0.4,0.8,1.2]]
FAMILIES={'F1_過去成績の加点':F1,'F2_H2減点':F2,'F3_補正持ち時計':F3}
ALL=F1+F2+F3
def cname(c): return f'{c[0]}|{c[1]}|{c[2]}'
def load_races():
    ex=BC.load_races(); BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
    key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig').set_index('rid')
    for rc in ex: rc['s']=np.array([key[(rc['rid'],int(u))] for u in rc['u']],float); rc['src']='existing'; rc['band']=RD.band_prerace.get(rc['rid'],'unk')
    H=pd.read_csv(f'{OUT}/horse_scores_2019_2026_v4.csv',encoding='utf-8-sig'); C=pd.read_pickle(f'{OUT}/C_horse_scores_v5mb.pkl')
    H=H.merge(C[['rid','umaban','mem']].rename(columns={'rid':'race_id'}),on=['race_id','umaban'],how='left')
    P=pd.read_pickle(f'{SRC}/A_payouts.pkl'); pays={r:[(frozenset(c),y) for c,y in zip(g.combo,g.yen)] for r,g in P.groupby('rid')}
    MM=pd.read_csv(f'{OUT}/s2_race_moisture.csv',encoding='utf-8-sig').set_index('rid')
    def band(m): return 'unk' if m!=m else ('乾<1.8' if m<1.8 else ('雨1.8-2.9' if m<3.0 else '重≥3.0'))
    rep=[]
    for rid,g in H[(H.date>='2020-01-01')&(H.date<='2022-12-31')].groupby('race_id',sort=True):
        if rid not in pays or len(g)<3 or not np.isfinite(g.score.values).all(): continue
        g=g.sort_values('umaban'); mem=g.mem.fillna(False).values.astype(bool); L=g.layer.iloc[0]
        ps=pays[rid]
        rc=dict(rid=rid,date=g.date.iloc[0],layer=L,method='age4_pl' if L=='≥4歳平場' else 'top3',u=g.umaban.values.astype(int),s=g.score.values.astype(float),
                mem=mem,mi=int(np.where(mem)[0][0]) if mem.any() else None,pays=ps,paysets=[c for c,y in ps],src='repro_v4',band=band(MM.s1_raw_dry.get(rid,np.nan)))
        rc['top3set']=frozenset().union(*rc['paysets']); rc['deadheat']=len(ps)>1
        rep.append(rc)
    return rep+ex
def zr(v):
    v=np.asarray(v,float); v=np.where(np.isnan(v),np.nanmean(v) if np.isfinite(v).any() else 0.0,v); s=v.std()
    return (v-v.mean())/s if s>1e-12 else np.zeros_like(v)
def zr_nan(v):
    v=pd.Series(np.asarray(v,float)); s=v.std(); return ((v-v.mean())/s).to_numpy() if (s==s and s>1e-12) else np.where(v.isna(),np.nan,0.0)
def features(races):
    d=pd.read_csv(f'{DD}/d_status_history_v4.csv',usecols=['rid','umaban','pre_prior_dnf_n','pre_prior_starts'])
    f=pd.read_csv(f'{DD}/f_breeder_owner_prior_v4.csv',usecols=['rid','umaban','pre_breeder_top3_rate_shrunk','pre_owner_top3_rate_shrunk'])
    g=pd.read_csv(f'{DD}/g_jockey_runner_all_v4.csv',usecols=['rid','umaban','pre_jockey_prior_top3_rate_shrunk'])
    T=d.merge(f,on=['rid','umaban'],how='outer').merge(g,on=['rid','umaban'],how='outer'); T['umaban']=T.umaban.astype(int)
    T['dnf']=-(T.pre_prior_dnf_n.fillna(0))/(T.pre_prior_starts.fillna(0)+5)
    T['breeder']=T.pre_breeder_top3_rate_shrunk; T['owner']=T.pre_owner_top3_rate_shrunk; T['jockey']=T.pre_jockey_prior_top3_rate_shrunk
    T=T.set_index(['rid','umaban'])
    a=pd.read_csv(f'{DD}/a_history_2019_2022_v2.csv',usecols=['date','horse_key','post_finish','post_time_sec'],low_memory=False); a=a[a.date.astype(str)<'2022']
    bk=pd.read_csv(f'{DD}/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','umaban','horse_key']).drop_duplicates(['rid','umaban'])
    bk['umaban']=bk.umaban.astype(int); HK=bk.set_index(['rid','umaban']).horse_key
    AG={k:g.sort_values('date') for k,g in a.groupby('horse_key')}
    TM=pd.read_pickle(f'{OUT}/s4_time_raw_all.pkl'); TM['umaban']=TM.umaban.astype(int); TM=TM.drop_duplicates(['rid','umaban']).set_index(['rid','umaban'])
    for rc in races:
        rc['sd']=float(np.std(rc['s']))
        if rc['layer']!='≥4歳平場': continue
        keys=[(rc['rid'],int(u)) for u in rc['u']]
        Z={b:zr([T[b].get(k,np.nan) for k in keys]) for b in BASE}
        rc['Z']={'+'.join(s):zr(np.mean([Z[b] for b in s],axis=0)) for s in SETS}
        h=[]
        for k in keys:
            gg=AG.get(HK.get(k))
            if gg is None: h.append((0,np.nan,np.nan)); continue
            p=gg[gg.date.astype(str)<min(rc['date'],'2022-01-01')]; v=p[p.post_finish.notna()]
            h.append((len(p),(v.post_finish<=3).mean() if len(v) else np.nan,v.post_time_sec.min() if v.post_time_sec.notna().any() else np.nan))
        h=np.array(h,float); rc['H2']=np.column_stack([zr_nan(h[:,j]) for j in range(3)])
        rc['placed']=np.array([1.0 if int(u) in rc['top3set'] else 0.0 for u in rc['u']])
        s=rc['s']; rc['zb']=(s-s.mean())/rc['sd'] if rc['sd']>1e-12 else np.zeros_like(s)
        rc['T']={}
        for src,dst in [('w3','z_time_w3'),('best3','z_time_best3'),('pmargin','z_prev_margin')]:
            v=pd.Series([TM[src].get(k,np.nan) for k in keys],dtype=float)
            v=v.fillna(v.median()); v=v.fillna(0.0); raw=-v; sd=raw.std()
            rc['T'][dst]=((raw-raw.mean())/sd).to_numpy() if (sd==sd and sd>1e-9) else np.zeros(len(v))
        order=sorted(range(len(s)),key=lambda k:(-s[k],rc['u'][k])); rk=np.empty(len(s),int); rk[order]=np.arange(1,len(s)+1); rc['rank']=rk
    return races
def outcome(rc,s):
    bidx=BC.box_idx(rc,s); b,h,p,cat=BC.outcome(rc,bidx); return h,p,int(cat=='0頭絡み'),'-'.join(map(str,sorted(b)))
def h2_fit(races,idx,lam):
    X=[];y=[]
    for i in idx:
        rc=races[i]; H=rc['H2']; miss=np.isnan(H).astype(float); X.append(np.column_stack([rc['zb'],np.nan_to_num(H),miss[:,1],miss[:,2]])); y.append(rc['placed'])
    X=np.vstack(X); y=np.concatenate(y); mu=X.mean(0); sd=X.std(0)+1e-9; Xs=(X-mu)/sd; Xa=np.column_stack([np.ones(len(Xs)),Xs]); A=Xa.T@Xa
    A[np.arange(1,A.shape[0]),np.arange(1,A.shape[0])]+=lam; b=np.linalg.solve(A,Xa.T@(y-y.mean())); m=(mu,sd,b)
    return m,float(h2_delta(X,m).std())
def h2_delta(X,m):
    mu,sd,b=m; X0=X.copy(); X0[:,1:]=0.0; return ((X-mu)/sd)@b[1:]-((X0-mu)/sd)@b[1:]
def adjust(rc,c,h2m=None):
    kind,a,p=c; s=rc['s']; sd=rc['sd']
    if kind=='bonus': return s+sd*p*rc['Z'][a]
    if kind=='h2':
        m,dsd,st=h2m; H=rc['H2']; miss=np.isnan(H).astype(float); X=np.column_stack([rc['zb'],np.nan_to_num(H),miss[:,1],miss[:,2]])
        return s+sd*np.minimum(h2_delta(X,m)/dsd*st,0.0)
    z=rc['T'][a]; w,t=p
    if kind=='timeA': return s+sd*w*np.where((rc['rank']>=4)&(rc['rank']<=7),np.maximum(z-t,0.0),0.0)
    if kind=='timeB': return s-sd*w*np.where(rc['rank']<=3,np.maximum(t-z,0.0),0.0)
    if kind=='timeP1': return s+sd*w*z
def run(races,c,idx,h2m=None):
    return {i:outcome(races[i],adjust(races[i],c,h2m)) for i in idx if races[i]['layer']=='≥4歳平場'}
def agg(res,base,idx):
    n=len(idx)
    if n==0: return dict(races=0)
    h=np.array([res.get(i,base[i])[0] for i in idx]); p=np.array([res.get(i,base[i])[1] for i in idx],float); z=np.array([res.get(i,base[i])[2] for i in idx])
    ps=np.sort(p)[::-1]
    return dict(races=n,hits=int(h.sum()),hit_rate=round(h.mean()*100,2),roi=round(p.sum()/(n*600)*100,2),zero=int(z.sum()),roi_ex_top3=round((p.sum()-ps[:3].sum())/((n-3)*600)*100,2) if n>3 else None)
def composite(a,b):
    return (a['hit_rate']-b['hit_rate'])+(a['roi']-b['roi'])/10-(a['zero']-b['zero'])/a['races']*100
`;
    await writeFile({ path: O + "/s4_common.py", contents: common });
    const sel = `#!/usr/bin/env python3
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
`;
    await writeFile({ path: O + "/s4_select_freeze.py", contents: sel });
    const ev = `#!/usr/bin/env python3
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
`;
    await writeFile({ path: O + "/s4_evaluate_once.py", contents: ev });
})().catch(e => { console.error("CELLERR", e && e.message); });
