#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys, os, json, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_part1 import *
T0=now()
races=load()
N=len(races)
dates=np.array([rc['date'] for rc in races]); years=np.array([rc['year'] for rc in races])
layer=np.array([rc['layer'] for rc in races]); band=np.array([rc['band'] for rc in races])
print('races', N, pd.Series(years).value_counts().sort_index().to_dict(), flush=True)

# 各レース×各選び方の結果
HIT=np.zeros((N,len(STRATS)),int); PAY=np.zeros((N,len(STRATS))); ZERO=np.zeros((N,len(STRATS)),int)
BOXES=[[None]*len(STRATS) for _ in range(N)]
RANKPOS=[None]*N; CF=[]
for i,rc in enumerate(races):
    o=rank_order(rc)
    pos={k:r+1 for r,k in enumerate(o)}
    RANKPOS[i]=[pos[k] for k,u in enumerate(rc['u']) if int(u) in rc['top3set']]
    CF.append(conf_features(rc,o))
    for j,st in enumerate(STRATS):
        b=strat_box(rc,st,o); h,p,z=outcome(rc,b)
        HIT[i,j]=h; PAY[i,j]=p; ZERO[i,j]=z; BOXES[i][j]='-'.join(str(int(rc['u'][k])) for k in sorted(b))
CFD={k:np.array([c[k] for c in CF],float) for k in CF[0]}
EV=(dates>='2024-01-01')&(dates<='2026-12-21')
base_ev=metrics(HIT[EV,0],PAY[EV,0],ZERO[EV,0])
print('baseline forward', base_ev, flush=True)
assert base_ev['hits']==362 and abs(base_ev['roi']-96.59)<0.01 and base_ev['zero']==532, base_ev

# ---------- 1. 自信度の定義の比較 ----------
def composite(train_mask, idx=None):
    parts=[]
    for k in ('gap13','gap34','negent'):
        parts.append(pct_rank_ref(CFD[k][train_mask], CFD[k]))
    return np.mean(parts,axis=0)
DEFS=['approx_conf','gap13','gap34','negent','composite']
rows=[]
actual_pay=np.array([max([y for c,y in rc['pays']],default=0) for rc in races],float)
for period,pm in [('2023',years==2023),('2020-2023',(years>=2020)&(years<=2023)),('2024-2026',EV)]:
    comp=composite((years>=2020)&(years<=2023))
    for d in DEFS:
        v=comp if d=='composite' else CFD[d]
        for L in ['全体']+LAYERS:
            m=pm if L=='全体' else pm&(layer==L)
            if m.sum()<20: continue
            # 荒れ＝0頭絡み（基準BOX）。自信度が低いほど荒れる想定なので -v で AUC
            a=auc(-v[m], ZERO[m,0])
            q=pd.qcut(pd.Series(v[m]).rank(method='first'),4,labels=['Q1低','Q2','Q3','Q4高'])
            rec=dict(period=period,definition=d,layer=L,races=int(m.sum()),auc_zero=round(a,4),
                     spearman_conf_vs_actual_payout=round(spearman(v[m],actual_pay[m]),4),
                     spearman_conf_vs_base_pay=round(spearman(v[m],PAY[m,0]),4))
            for lab in ['Q1低','Q2','Q3','Q4高']:
                mm=np.asarray(q==lab)
                rec[f'{lab}_zero_rate']=round(float(ZERO[m,0][mm].mean()*100),2)
                rec[f'{lab}_mean_actual_payout']=round(float(actual_pay[m][mm].mean()),0)
                rec[f'{lab}_base_roi']=round(float(PAY[m,0][mm].sum()/(mm.sum()*STAKE)*100),2)
                rec[f'{lab}_base_hits']=int(HIT[m,0][mm].sum())
            rows.append(rec)
AUC=pd.DataFrame(rows); save_csv('confidence_definitions_auc.csv', AUC)
print(AUC[(AUC.layer=='全体')][['period','definition','auc_zero','spearman_conf_vs_actual_payout','Q1低_base_roi','Q4高_base_roi','Q1低_zero_rate','Q4高_zero_rate']].to_string(), flush=True)

# ---------- 選び方ごとの単独成績（参考） ----------
rows=[]
for period,pm in [('2023',years==2023),('2020-2023',(years>=2020)&(years<=2023)),('2024-2026',EV)]:
    for j,st in enumerate(STRATS):
        for L in ['全体']+LAYERS:
            m=pm if L=='全体' else pm&(layer==L)
            r=metrics(HIT[m,j],PAY[m,j],ZERO[m,j]); hp=PAY[m,j][HIT[m,j]==1]
            r.update(period=period,strategy=st,layer=L,hit_pay_median=float(np.median(hp)) if len(hp) else None,hit_pay_mean=round(float(hp.mean()),0) if len(hp) else None)
            rows.append(r)
save_csv('strategy_alone_reference.csv', pd.DataFrame(rows))

# ---------- ルール探索 ----------
QS=np.round(np.arange(0.1,0.91,0.1),2)
def cut_candidates(k, kind):
    if kind=='quantile':
        return [tuple(np.round(np.arange(1,k)/k,4))]
    return list(itertools.combinations(QS, k-1))

def thresholds(vals_train, k, kind, qs):
    if kind=='quantile':
        return [float(np.quantile(vals_train, q)) for q in np.arange(1,k)/k]
    return [float(np.quantile(vals_train, q)) for q in qs]

def assign(v, thr):
    return np.searchsorted(np.asarray(thr,float), v, side='right')

def pick_strategy(mask, min_n=30):
    """帯の中で、的中と回収率がともに基準以上の選び方のうち的中最大→回収率最大。無ければ基準のまま。"""
    n=int(mask.sum())
    if n<min_n: return 0, 'small_band'
    bh=HIT[mask,0].sum(); bp=PAY[mask,0].sum()
    best=0; key=None
    for j in range(1,len(STRATS)):
        h=HIT[mask,j].sum(); p=PAY[mask,j].sum()
        if h>=bh and p>=bp and (h>bh or p>bp):
            kk=(h,p)
            if key is None or kk>key: key=kk; best=j
    return best, ('both_up' if best else 'keep_base')

def build_rule(train_mask, d, k, kind, scope, comp):
    v=comp if d=='composite' else CFD[d]
    best=None
    for qs in cut_candidates(k, kind):
        groups = ['all'] if scope=='global' else LAYERS
        thr_by={}; strat_by={}
        for g in groups:
            gm = train_mask if g=='all' else train_mask&(layer==g)
            thr=thresholds(v[gm], k, kind, qs)
            t=assign(v, thr)
            st=[]
            for b in range(k):
                j,_=pick_strategy(gm&(t==b))
                st.append(j)
            thr_by[g]=thr; strat_by[g]=st
        # 学習期間での成績
        choice=apply_rule_arrays(v, dict(scope=scope,k=k,thr=thr_by,strat=strat_by), train_mask)
        h=HIT[train_mask, choice[train_mask]].sum() if False else None
        idx=np.where(train_mask)[0]
        hh=HIT[idx, choice[idx]]; pp=PAY[idx, choice[idx]]
        bh=HIT[idx,0].sum(); bp=PAY[idx,0].sum()
        both = hh.sum()>=bh and pp.sum()>=bp
        score=(int(both), int(hh.sum()), float(pp.sum()))
        if best is None or score>best[0]:
            best=(score, qs, thr_by, strat_by)
    score,qs,thr_by,strat_by=best
    return dict(definition=d,k=k,cut=kind,scope=scope,q=list(qs),thr=thr_by,strat={g:[STRATS[j] for j in s] for g,s in strat_by.items()},
                train_both_up=bool(score[0]), train_hits=score[1], train_pay=score[2])

def apply_rule_arrays(v, rule, mask=None):
    choice=np.zeros(N,int)
    k=rule['k']
    if rule['scope']=='global':
        t=assign(v, rule['thr']['all'])
        st=[STRATS.index(s) if isinstance(s,str) else s for s in rule['strat']['all']]
        choice=np.array([st[b] for b in t])
    else:
        for g in LAYERS:
            t=assign(v, rule['thr'][g]); st=[STRATS.index(s) if isinstance(s,str) else s for s in rule['strat'][g]]
            m=layer==g
            choice[m]=np.array([st[b] for b in t[m]])
    return choice

def rule_tier(v, rule):
    tier=np.zeros(N,int)
    if rule['scope']=='global':
        tier=assign(v, rule['thr']['all'])
    else:
        for g in LAYERS:
            m=layer==g; tier[m]=assign(v[m], rule['thr'][g])
    return tier

def search(train_mask, scopes=('global','layer')):
    comp=composite(train_mask)
    res=[]
    for d in DEFS:
        for k in (2,3,4):
            for kind in ('quantile','value'):
                for scope in scopes:
                    r=build_rule(train_mask,d,k,kind,scope,comp)
                    res.append(r)
    return res, comp

def select(cands, train_mask):
    idx=np.where(train_mask)[0]
    bh=HIT[idx,0].sum(); bp=PAY[idx,0].sum()
    scored=[]
    for c in cands:
        both=c['train_hits']>=bh and c['train_pay']>=bp
        scored.append((int(both), c['train_hits'], c['train_pay'], -c['k'], c))
    scored.sort(key=lambda x:x[:4], reverse=True)
    return scored[0][4], bh, bp

SEL={}
grid_rows=[]
for selname, tm in [('sel2023', years==2023), ('sel2020_2023', (years>=2020)&(years<=2023))]:
    cands, comp = search(tm)
    for scope in ('global','layer'):
        sub=[c for c in cands if c['scope']==scope]
        best,bh,bp=select(sub, tm)
        SEL[(selname,scope)]=dict(rule=best, train_base_hits=int(bh), train_base_pay=float(bp), train_races=int(tm.sum()))
    for c in cands:
        grid_rows.append(dict(selection=selname, **{k:(json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v) for k,v in c.items()}, train_base_hits=int(HIT[tm,0].sum()), train_base_roi=round(PAY[tm,0].sum()/(tm.sum()*STAKE)*100,2),
                              train_roi=round(c['train_pay']/(tm.sum()*STAKE)*100,2)))
save_csv('selection_grid.csv', pd.DataFrame(grid_rows))
frozen=dict(frozen_at=now()+' JST', note='選択は2023年以前のみ。2024年以降の結果は見ていない。雨/通常モデル切替は対象外。',
            strategies=STRATS, definitions=DEFS,
            rules={f'{a}|{b}':v for (a,b),v in SEL.items()})
dump('frozen_rule.json', frozen)
print('frozen', frozen['frozen_at'], flush=True)
for kk,v in SEL.items(): print(kk, json.dumps(v['rule'],ensure_ascii=False), v['train_base_hits'], flush=True)

# ---------- 前向き評価（固定ルール） ----------
def comp_for(rule_sel):
    return composite((years>=2020)&(years<=2023)) if rule_sel=='sel2020_2023' else composite(years==2023)

def eval_choice(choice, mask):
    idx=np.where(mask)[0]
    return HIT[idx,choice[idx]], PAY[idx,choice[idx]], ZERO[idx,choice[idx]]

def boot(mask, choice, nb=1000, seed=20270101):
    idx=np.where(mask)[0]
    dd=dates[idx]; h=HIT[idx,choice[idx]]; p=PAY[idx,choice[idx]]; hb=HIT[idx,0]; pb=PAY[idx,0]
    days=np.unique(dd); di={d:i for i,d in enumerate(days)}
    G=np.zeros((len(days),5))
    for d,a,b,c,e in zip(dd,h,hb,p,pb): G[di[d]] += (1,a,b,c,e)
    rng=np.random.default_rng(seed)
    S=G[rng.integers(0,len(G),(nb,len(G)))].sum(1)
    dh=S[:,1]-S[:,2]; droi=(S[:,3]-S[:,4])/(S[:,0]*STAKE)*100
    return dict(days=len(days), d_hits=int(h.sum()-hb.sum()), d_hits_ci=[float(np.percentile(dh,2.5)),float(np.percentile(dh,97.5))],
                p_hits_le0=float((dh<=0).mean()),
                d_roi_pt=round(float((p.sum()-pb.sum())/(len(idx)*STAKE)*100),2), d_roi_ci=[round(float(np.percentile(droi,2.5)),2),round(float(np.percentile(droi,97.5)),2)],
                p_roi_le0=float((droi<=0).mean()))

FWD={}
summ=[]
for (selname,scope),v in SEL.items():
    rule=v['rule']; comp=comp_for(selname)
    vv=comp if rule['definition']=='composite' else CFD[rule['definition']]
    choice=apply_rule_arrays(vv, rule)
    FWD[(selname,scope)]=(rule,choice,vv)
    h,p,z=eval_choice(choice, EV)
    m=metrics(h,p,z); b=boot(EV, choice)
    changed=int((choice[EV]!=0).sum())
    summ.append(dict(rule=f'{selname}|{scope}', definition=rule['definition'], k=rule['k'], cut=rule['cut'], **m, changed_races=changed,
                     d_hits=m['hits']-base_ev['hits'], d_roi=round(m['roi']-base_ev['roi'],2), **{f'boot_{k}':vv_ for k,vv_ in b.items()}))
SUM=pd.DataFrame(summ); save_csv('forward_summary_frozen.csv', SUM)
print(SUM.to_string(), flush=True)

# ---------- 内訳 ----------
def breakdown(choice, vv, rule, label):
    tier=rule_tier(vv, rule)
    rows=[]
    idxE=EV
    slices=[('全体', idxE)]
    for b in range(rule['k']): slices.append((f'帯{b+1}', idxE&(tier==b)))
    for L in LAYERS: slices.append((L, idxE&(layer==L)))
    for y in (2024,2025,2026): slices.append((str(y), idxE&(years==y)))
    for bd in sorted(set(band[idxE])): slices.append((f'水分帯 {bd}', idxE&(band==bd)))
    for L in LAYERS:
        for b in range(rule['k']): slices.append((f'{L}×帯{b+1}', idxE&(layer==L)&(tier==b)))
    for name,m in slices:
        idx=np.where(m)[0]
        if len(idx)==0: continue
        a=metrics(HIT[idx,choice[idx]],PAY[idx,choice[idx]],ZERO[idx,choice[idx]])
        bb=metrics(HIT[idx,0],PAY[idx,0],ZERO[idx,0])
        hp=PAY[idx,choice[idx]][HIT[idx,choice[idx]]==1]
        rows.append(dict(rule=label, slice=name, races=a['races'], hits=a['hits'], roi=a['roi'], zero=a['zero'], roi_ex3=a['roi_ex3'],
                         base_hits=bb['hits'], base_roi=bb['roi'], base_zero=bb['zero'], base_roi_ex3=bb['roi_ex3'],
                         d_hits=a['hits']-bb['hits'], d_roi=round(a['roi']-bb['roi'],2) if a['roi']==a['roi'] else None,
                         hit_pay_median=float(np.median(hp)) if len(hp) else None, hit_pay_mean=round(float(hp.mean()),0) if len(hp) else None,
                         changed=int((choice[idx]!=0).sum())))
    return rows
bd=[]
for (selname,scope),(rule,choice,vv) in FWD.items():
    bd+=breakdown(choice, vv, rule, f'{selname}|{scope}')
BD=pd.DataFrame(bd); save_csv('forward_breakdown.csv', BD)

# 帯ごとの1〜3着馬のモデル順位分布
rows=[]
for (selname,scope),(rule,choice,vv) in FWD.items():
    tier=rule_tier(vv, rule)
    for period,pm in [('2023以前選択期間', (years==2023) if selname=='sel2023' else ((years>=2020)&(years<=2023))), ('2024-2026', EV)]:
        for b in range(rule['k']):
            m=pm&(tier==b)
            ranks=[r for i in np.where(m)[0] for r in RANKPOS[i]]
            if not ranks: continue
            cnt=pd.Series(ranks).value_counts()
            tot=len(ranks)
            rec=dict(rule=f'{selname}|{scope}', period=period, tier=b+1, races=int(m.sum()), placed_horses=tot)
            for rr in range(1,11): rec[f'rank{rr}']=round(float(cnt.get(rr,0)/tot*100),1)
            rec['rank8plus']=round(float(sum(c for r,c in cnt.items() if r>=8)/tot*100),1)
            rec['rank4to7']=round(float(sum(cnt.get(r,0) for r in range(4,8))/tot*100),1)
            rows.append(rec)
save_csv('tier_placed_rank_distribution.csv', pd.DataFrame(rows))

# 選び方ごとの当たり配当分布（2024-2026）
rows=[]
for j,st in enumerate(STRATS):
    hp=PAY[EV,j][HIT[EV,j]==1]
    rows.append(dict(strategy=st, hits=int(len(hp)), median=float(np.median(hp)) if len(hp) else None, mean=round(float(hp.mean()),0) if len(hp) else None,
                     p25=float(np.percentile(hp,25)) if len(hp) else None, p75=float(np.percentile(hp,75)) if len(hp) else None, max=float(hp.max()) if len(hp) else None))
save_csv('strategy_hit_payout_distribution.csv', pd.DataFrame(rows))

# ---------- 拡大型・移動窓（各評価年の前だけで選び直す） ----------
wf=[]
wf_choices={}
for scheme in ('expanding','rolling'):
    for scope in ('global','layer'):
        choice_all=np.zeros(N,int); info=[]
        for Y in (2024,2025,2026):
            if scheme=='expanding': tm=(years>=2023)&(years<Y)
            else: tm=(years==Y-1)
            cands,_=search(tm, scopes=(scope,))
            best,bh,bp=select(cands, tm)
            comp=composite(tm)
            vv=comp if best['definition']=='composite' else CFD[best['definition']]
            ch=apply_rule_arrays(vv,best)
            ym=years==Y
            choice_all[ym]=ch[ym]
            info.append(dict(eval_year=Y, train=('2023〜'+str(Y-1)) if scheme=='expanding' else str(Y-1), definition=best['definition'], k=best['k'], cut=best['cut'],
                             strat=json.dumps(best['strat'],ensure_ascii=False), train_hits=best['train_hits'], train_base_hits=int(bh)))
        wf_choices[(scheme,scope)]=choice_all
        h,p,z=eval_choice(choice_all, EV); m=metrics(h,p,z); b=boot(EV, choice_all)
        rec=dict(scheme=scheme, scope=scope, **m, d_hits=m['hits']-base_ev['hits'], d_roi=round(m['roi']-base_ev['roi'],2), **{f'boot_{k}':x for k,x in b.items()})
        for y in (2024,2025,2026):
            ym=EV&(years==y); hh,pp,zz=eval_choice(choice_all, ym); mm=metrics(hh,pp,zz); bm=metrics(HIT[ym,0],PAY[ym,0],ZERO[ym,0])
            rec[f'{y}_hits']=mm['hits']; rec[f'{y}_base_hits']=bm['hits']; rec[f'{y}_roi']=mm['roi']; rec[f'{y}_base_roi']=bm['roi']
        wf.append(rec)
        for x in info: x.update(scheme=scheme, scope=scope)
        wf_choices[(scheme,scope,'info')]=info
WF=pd.DataFrame(wf); save_csv('walkforward_summary.csv', WF)
save_csv('walkforward_selected_rules.csv', pd.DataFrame([x for kk,v in wf_choices.items() if len(kk)==3 for x in v]))
print(WF.to_string(), flush=True)

# ---------- 全候補の前向き成績（事後の参考。選択には使わない） ----------
rows=[]
for selname, tm in [('sel2023', years==2023), ('sel2020_2023', (years>=2020)&(years<=2023))]:
    cands, comp = search(tm)
    for c in cands:
        vv=comp if c['definition']=='composite' else CFD[c['definition']]
        ch=apply_rule_arrays(vv,c)
        h,p,z=eval_choice(ch, EV); m=metrics(h,p,z)
        rec=dict(selection=selname, definition=c['definition'], k=c['k'], cut=c['cut'], scope=c['scope'], strat=json.dumps(c['strat'],ensure_ascii=False),
                 train_both_up=c['train_both_up'], train_hits=c['train_hits'], train_roi=round(c['train_pay']/(tm.sum()*STAKE)*100,2),
                 **m, d_hits=m['hits']-base_ev['hits'], d_roi=round(m['roi']-base_ev['roi'],2), changed=int((ch[EV]!=0).sum()))
        for y in (2024,2025,2026):
            ym=EV&(years==y); rec[f'{y}_d_hits']=int(HIT[ym,ch[ym]].sum()-HIT[ym,0].sum()); rec[f'{y}_d_roi']=round(float((PAY[ym,ch[ym]].sum()-PAY[ym,0].sum())/(ym.sum()*STAKE)*100),2)
        b=boot(EV,ch,nb=500)
        rec['boot_p_roi_le0']=b['p_roi_le0']; rec['boot_p_hits_le0']=b['p_hits_le0']
        rec['boot_d_roi_ci']=json.dumps(b['d_roi_ci']); rec['boot_d_hits_ci']=json.dumps(b['d_hits_ci'])
        rows.append(rec)
ALL=pd.DataFrame(rows)
def holm(ps):
    ps=np.asarray(ps,float); m=len(ps); o=np.argsort(ps); adj=np.zeros(m); run=0
    for r_,i in enumerate(o): run=max(run, min(1,(m-r_)*ps[i])); adj[i]=run
    return adj
# Holm: 候補全体（変更のある候補）について、回収率差と的中差の片側pをそれぞれ補正
ALL['holm_p_roi']=np.nan; ALL['holm_p_hits']=np.nan
for selname in ALL.selection.unique():
    m=(ALL.selection==selname)&(ALL.changed>0)
    if m.sum():
        ALL.loc[m,'holm_p_roi']=holm(ALL.loc[m,'boot_p_roi_le0'])
        ALL.loc[m,'holm_p_hits']=holm(ALL.loc[m,'boot_p_hits_le0'])
save_csv('all_candidates_forward_posthoc.csv', ALL)
print('candidates', len(ALL), 'both up forward', int(((ALL.d_hits>=0)&(ALL.d_roi>=0)&(ALL.changed>0)).sum()), flush=True)
print(ALL.sort_values(['d_hits','d_roi'],ascending=False).head(15)[['selection','definition','k','cut','scope','train_hits','hits','d_hits','roi','d_roi','changed','holm_p_roi','holm_p_hits']].to_string(), flush=True)

# レース単位の出力
rl=pd.DataFrame(dict(rid=[rc['rid'] for rc in races], date=dates, layer=layer, band_prerace=band, src=[rc['src'] for rc in races]))
for k in CFD: rl[k]=CFD[k]
for j,st in enumerate(STRATS):
    rl[f'hit_{st}']=HIT[:,j]; rl[f'pay_{st}']=PAY[:,j]; rl[f'zero_{st}']=ZERO[:,j]; rl[f'box_{st}']= [BOXES[i][j] for i in range(N)]
for (selname,scope),(rule,choice,vv) in FWD.items():
    rl[f'choice_{selname}_{scope}']=[STRATS[c] for c in choice]
    rl[f'tier_{selname}_{scope}']=rule_tier(vv,rule)+1
for (scheme,scope),ch in wf_choices.items():
    if len((scheme,scope))==2: rl[f'choice_wf_{scheme}_{scope}']=[STRATS[c] for c in ch]
save_csv('race_level_all.csv', rl)
print('done', T0, now(), flush=True)
