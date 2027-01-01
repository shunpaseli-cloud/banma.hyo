#!/usr/bin/env python3
"""前向き版（半年刻み拡張窓）と開催日ブートストラップ。run_reference.py の関数を再利用する。"""
import pandas as pd, numpy as np, pickle, io, contextlib
OUT='/home/workdir/banma-hyo/validations/fourth_horse_addon_20270101/'
src=open(OUT+'run_reference.py').read()
# run_reference writes files; reuse its definitions without re-running its output section
head=src.split('# race-level for key conditions')[0]
head=head.replace("M.to_csv(OUT+'candidate_metrics_full.csv',index=False)","pass").replace("S.to_csv(OUT+'candidate_metrics_by_slice.csv',index=False)","pass")
ns={}
with contextlib.redirect_stdout(io.StringIO()):
    exec(head, ns)
race=ns['race']; build_conditions=ns['build_conditions']; apply=ns['apply']; summarize=ns['summarize']; ALL=ns['ALL']
LAYERS=ns['LAYERS']; BANDS=ns['BANDS']
rng=np.random.default_rng(20270101)

race['half_start']=race.half.map(lambda s: s[:4]+('-01-01' if s.endswith('前半') else '-07-01'))
tests=['2024前半','2024後半','2025前半','2025後半','2026前半','2026後半']
starts={'2024前半':'2024-01-01','2024後半':'2024-07-01','2025前半':'2025-01-01','2025後半':'2025-07-01','2026前半':'2026-01-01','2026後半':'2026-07-01'}

sel_rows=[]; fwd_parts=[]; cand_train_rows=[]
for t in tests:
    st=starts[t]
    train=(race.date<st).values
    test=(race.half==t).values
    conds=build_conditions(train)
    best=None; evals=[]
    for name,c in conds.items():
        if not c['prerace']: continue
        res=apply(c)
        s=summarize(res,train)
        s.update(test_half=t, cond=name, train_races=int(train.sum()))
        cand_train_rows.append(s)
        if name=='C00_何も足さない': continue
        if s['added']>=100 and s['extra_roi']>=100:
            key=(s['extra_roi'], s['roi'], s['d_hits'], -s['added'])
            evals.append((key,name))
    if evals:
        evals.sort(key=lambda x: (x[0][0],x[0][1],x[0][2],x[0][3], ), reverse=True)
        # tie by name ascending
        top=evals[0][0]
        tied=sorted([n for k,n in evals if k==top])
        chosen=tied[0]
    else:
        chosen='C00_何も足さない'
    res=apply(conds[chosen])
    part=pd.DataFrame(dict(rid=race.rid, date=race.date, half=race.half, year=race.year, layer=race.layer, band_prerace=race.band_prerace, band_official=race.band_official,
        chosen=chosen, added=res['added'].astype(int), addu=res['addu'], hit=res['hit'], pay=res['pay'], zero=res['zero'], inv=res['inv'],
        hit3=race.hit3, pay3=race.pay3, zero3=race.zero3))[test]
    fwd_parts.append(part)
    tr_s=summarize(res,train); te_s=summarize(res,test)
    sel_rows.append(dict(test_half=t, chosen=chosen, n_eligible=len(evals), train_added=tr_s['added'], train_extra_roi=tr_s['extra_roi'], train_roi=tr_s['roi'],
        test_races=te_s['races'], test_added=te_s['added'], test_hits=te_s['hits'], test_base_hits=te_s['base_hits'], test_roi=te_s['roi'], test_base_roi=te_s['base_roi'],
        test_zero=te_s['zero'], test_base_zero=te_s['base_zero'], test_extra_invest=te_s['extra_invest'], test_extra_payout=te_s['extra_payout'], test_extra_roi=te_s['extra_roi']))
SEL=pd.DataFrame(sel_rows); SEL.to_csv(OUT+'forward_selections.csv',index=False)
pd.DataFrame(cand_train_rows).to_csv(OUT+'forward_train_candidate_metrics.csv',index=False)
F=pd.concat(fwd_parts,ignore_index=True); F.to_csv(OUT+'forward_race_level.csv',index=False)
print(SEL.to_string(index=False))

def agg(d, added_col='added'):
    n=len(d); na=int(d[added_col].sum())
    inv=d.inv.sum(); pay=d.pay.sum()
    extra=1800*na; dpay=float((d.pay-d.pay3)[d[added_col]==1].sum())
    a=d[d[added_col]==1]
    return dict(races=n, added=na, hits=int(d.hit.sum()), hit_rate=round(d.hit.mean()*100,2), invest=inv, payout=pay, roi=round(pay/inv*100,2), zero=int(d.zero.sum()),
        base_hits=int(d.hit3.sum()), base_hit_rate=round(d.hit3.mean()*100,2), base_invest=600*n, base_payout=float(d.pay3.sum()), base_roi=round(d.pay3.sum()/(600*n)*100,2), base_zero=int(d.zero3.sum()),
        added_hits=int(a.hit.sum()), added_base_hits=int(a.hit3.sum()), extra_invest=extra, extra_payout=dpay, extra_roi=round(dpay/extra*100,2) if na else np.nan)
print('FORWARD total', agg(F))

# reference fixed conditions on the forward period, using full-period definitions (post-hoc)
ref=pickle.load(open(OUT+'_ref_results.pkl','rb'))
fw=(race.half.isin(tests)).values
M=pd.read_csv(OUT+'candidate_metrics_full.csv')
elig=M[(M.prerace)&(M.added>=100)&(M.cond!='C00_何も足さない')].sort_values(['extra_roi','roi'],ascending=False)
ref_names=list(elig.cond.head(5))
# also best by overall roi
ref_names+= [c for c in M[M.prerace].sort_values('roi',ascending=False).cond.head(3) if c not in ref_names]
main_names=['C01_全レース4位を足す','T_prevtime12','T_prevtime13','T_ti12','T_ti13','T_fourth_prevtime12','T_fourth_ti12','G34_q20','G34_q33','G34_q50','CONF_g13_q20','CONF_g13_q33','CONF_g13_q50']
print('reference picks', ref_names)

def frame_for(name):
    r=ref['results'][name]
    return pd.DataFrame(dict(rid=race.rid, date=race.date, half=race.half, year=race.year, layer=race.layer, band_prerace=race.band_prerace, band_official=race.band_official,
        added=r['added'].astype(int), addu=r['addu'], hit=r['hit'], pay=r['pay'], zero=r['zero'], inv=r['inv'], hit3=race.hit3, pay3=race.pay3, zero3=race.zero3))

rows=[]
for nm in ref_names+main_names:
    d=frame_for(nm)
    for scope,dd in [('全期間',d),('前向き期間',d[fw])]:
        a=agg(dd); a.update(cond=nm, scope=scope); rows.append(a)
        for y,g in dd.groupby('year'):
            a=agg(g); a.update(cond=nm, scope=scope+'|年', group=str(y)); rows.append(a)
        for L in LAYERS:
            g=dd[dd.layer==L]; a=agg(g); a.update(cond=nm, scope=scope+'|層', group=L); rows.append(a)
        for col,lab in [('band_prerace','発走前'),('band_official','公式当日')]:
            for bd in BANDS+['不明']:
                g=dd[dd[col]==bd]
                if len(g)==0: continue
                a=agg(g); a.update(cond=nm, scope=scope+'|水分帯_'+lab, group=bd); rows.append(a)
REF=pd.DataFrame(rows); REF.to_csv(OUT+'reference_and_main_by_scope.csv',index=False)

# forward breakdowns
rows=[]
for scope,col,vals in [('層','layer',LAYERS),('年','year',[2024,2025,2026]),('半期','half',tests),('水分帯_発走前','band_prerace',BANDS+['不明']),('水分帯_公式当日','band_official',BANDS+['不明'])]:
    for v in vals:
        g=F[F[col]==v]
        if len(g)==0: continue
        a=agg(g); a.update(scope=scope, group=str(v)); rows.append(a)
for L in LAYERS:
    for col,lab in [('band_prerace','発走前'),('band_official','公式当日')]:
        for bd in BANDS:
            g=F[(F.layer==L)&(F[col]==bd)]
            if len(g)==0: continue
            a=agg(g); a.update(scope='層×水分帯_'+lab, group=f'{L}|{bd}'); rows.append(a)
FB=pd.DataFrame(rows); FB.to_csv(OUT+'forward_breakdown.csv',index=False)

# bootstrap by meeting day
def boot(d, B=2000):
    days=d.date.unique()
    idx={k:np.where(d.date.values==k)[0] for k in days}
    hit=d.hit.values; pay=d.pay.values; inv=d.inv.values; h3=d.hit3.values; p3=d.pay3.values; ad=d.added.values
    out=[]
    for b in range(B):
        pick=rng.choice(days,size=len(days),replace=True)
        ii=np.concatenate([idx[k] for k in pick])
        na=ad[ii].sum()
        roi=pay[ii].sum()/inv[ii].sum()*100
        broi=p3[ii].sum()/(600*len(ii))*100
        ex=(pay[ii]-p3[ii])[ad[ii]==1].sum()/(1800*na)*100 if na else np.nan
        out.append((hit[ii].sum()-h3[ii].sum(), roi-broi, ex))
    o=np.array(out,dtype=float)
    res={}
    for j,nm in enumerate(['d_hits','d_roi','extra_roi']):
        v=o[:,j]; v=v[~np.isnan(v)]
        res[nm+'_lo']=round(np.percentile(v,2.5),2) if len(v) else np.nan
        res[nm+'_hi']=round(np.percentile(v,97.5),2) if len(v) else np.nan
        res[nm+'_p_extra_roi_ge100' if nm=='extra_roi' else nm+'_p_gt0']=round((v>=100).mean(),3) if nm=='extra_roi' else round((v>0).mean(),3)
    res['days']=len(days)
    return res
brows=[]
b=boot(F); b.update(series='前向き版', scope='前向き期間'); brows.append(b)
for nm in dict.fromkeys(ref_names+main_names):
    d=frame_for(nm)
    for scope,dd in [('全期間',d),('前向き期間',d[fw])]:
        b=boot(dd); b.update(series=nm, scope=scope); brows.append(b)
    # added races only: extra roi by year? skip
BS=pd.DataFrame(brows); BS.to_csv(OUT+'bootstrap_by_meeting_day.csv',index=False)
pd.set_option('display.width',250)
print(BS.to_string(index=False))
print(REF[REF.scope.isin(['全期間','前向き期間'])][['cond','scope','added','hits','hit_rate','roi','zero','base_hits','base_roi','base_zero','d_hits','added_hits','added_base_hits','extra_invest','extra_payout','extra_roi']].to_string(index=False))
