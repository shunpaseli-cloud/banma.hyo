
# ======================= evaluate =======================
if stage=='evaluate':
    log('start evaluate', now())
    PRE=json.load(open(f'{OUT}/preregistered.json'))
    ADD=json.load(open(f'{OUT}/preregistered_addendum.json'))
    S, info = expanding_preds([2022,2023])
    # 最終モデル: 2020〜2023で学習、2024〜2026を予測
    fin=pd.DataFrame(index=D.index)
    fin['p_raw']=np.nan
    fin.loc[EV,'p_raw']=logit_fit_predict(TR, EV)
    for t in ['hit_only','all']:
        for k in ['ridge','gbdt']:
            pr,n=pay_fit_predict(k,t,TR,EV); fin[f'lp_{t}_{k}']=np.nan; fin.loc[EV,f'lp_{t}_{k}']=pr
    # 校正: 選択期間の拡大型予測に当てはめて固定
    cals={}
    for method in ['none','platt_global','platt_layer','iso_global','iso_layer']:
        cals[method]=fit_calibrator(method, S.p_raw.values[SEL], y_hit[SEL], layer[SEL])
    dump('calibrators_fitted_on_selection.json', cals)
    CH=PRE['calibration']['chosen']; LAYC=ADD['layer_calibration_for_display']
    p_pre=np.full(len(D),np.nan); p_pre[EV]=apply_calibrator(cals[CH], fin.p_raw.values[EV], layer[EV])
    p_lay=np.full(len(D),np.nan); p_lay[EV]=apply_calibrator(cals[LAYC], fin.p_raw.values[EV], layer[EV])
    p_pg=np.full(len(D),np.nan); p_pg[EV]=apply_calibrator(cals['platt_global'], fin.p_raw.values[EV], layer[EV])
    # 配当: 選択で選ばれたもの。スメアリングは選択期間の的中レース残差
    PT,PK=PRE['payout_model']['chosen_target'], PRE['payout_model']['chosen_model']
    col=f'lp_{PT}_{PK}'
    hm=SEL&(D.hit.values==1)
    smear=float(np.mean(D.pay.values[hm]/np.exp(S.loc[hm,col].values)))
    smear_tri=float(np.mean(D.tri_pay.values[SEL]/np.exp(S.loc[SEL,col].values)))
    pred_pay=np.exp(fin[col].values)*smear
    # 比較用: もう一方の学習対象（同じ ridge）
    alt_t='hit_only' if PT=='all' else 'all'
    altcol=f'lp_{alt_t}_ridge'
    smear_alt=float(np.mean(D.pay.values[hm]/np.exp(S.loc[hm,altcol].values)))
    pred_pay_alt=np.exp(fin[altcol].values)*smear_alt
    ev_pre=p_pre*pred_pay/STAKE
    ev_lay=p_lay*pred_pay/STAKE
    ev_alt=p_pre*pred_pay_alt/STAKE
    # 層の中の相対自信度: 学習期間（選択期間の拡大型予測）の同じ層の分布に対する百分位
    def pct_within(ref_vals, ref_lay, vals, lay):
        out=np.full(len(vals),np.nan)
        for L in LAYERS:
            ref=np.sort(ref_vals[ref_lay==L]); m=(lay==L)&~np.isnan(vals)
            out[m]=np.searchsorted(ref, vals[m], side='right')/max(len(ref),1)
        return out
    # 選択期間の予測を校正したもの（参照分布）
    sel_p_lay=apply_calibrator(cals[LAYC], S.p_raw.values[SEL], layer[SEL])
    sel_ev=apply_calibrator(cals[CH], S.p_raw.values[SEL], layer[SEL])*np.exp(S.loc[SEL,col].values)*smear/STAKE
    rel_p=np.full(len(D),np.nan); rel_p[EV]=pct_within(sel_p_lay, layer[SEL], p_lay[EV], layer[EV])
    rel_ev=np.full(len(D),np.nan); rel_ev[EV]=pct_within(sel_ev, layer[SEL], ev_pre[EV], layer[EV])
    # 層と頭数の効果の分離: 選択期間で logit(p) ~ 層 + log(頭数) を当てはめ、残差を「層・頭数を除いた自信度」とする
    def sep_design(m):
        return np.column_stack([np.ones(m.sum()), (layer[m]=='≥4歳平場').astype(float), (layer[m]=='重賞').astype(float), np.log(D.n_field.values[m])])
    from numpy.linalg import lstsq
    beta=lstsq(sep_design(SEL), lg(S.p_raw.values[SEL]), rcond=None)[0]
    beta_nf_only=lstsq(np.column_stack([np.ones(SEL.sum()), np.log(D.n_field.values[SEL])]), lg(S.p_raw.values[SEL]), rcond=None)[0]
    resid=np.full(len(D),np.nan); resid[EV]=lg(fin.p_raw.values[EV]) - sep_design(EV)@beta
    prev=D.frozen_hit_logit.values
    R=D[['rid','date','year','layer','band','n_field','hit','pay','zero','n_in','tri_pay','box','box_rank_sum','box_rank_max']].copy()
    R['prev_frozen_hit_logit']=prev
    R['p_raw']=fin.p_raw.values; R['p_prereg']=p_pre; R['p_layer_cal']=p_lay; R['p_platt_global']=p_pg
    R['pred_log_pay']=fin[col].values; R['pred_pay']=pred_pay; R['pred_pay_alt']=pred_pay_alt
    R['ev_prereg']=ev_pre; R['ev_layer_cal']=ev_lay; R['ev_alt_payout']=ev_alt
    R['rel_p_within_layer_pct']=rel_p; R['rel_ev_within_layer_pct']=rel_ev
    R['p_resid_layer_nfield']=resid
    R=R[EV].copy()
    save_csv('race_predictions_ev_forward.csv', R)
    log('smear', smear, 'smear_tri', smear_tri, 'smear_alt', smear_alt, 'sep beta', beta.tolist())

    # ---------- 基準の確認 ----------
    base=dict(races=int(len(R)), hits=int(R.hit.sum()), roi=round(R.pay.sum()/(len(R)*STAKE)*100,2), zero=int(R.zero.sum()))
    log('baseline', base)
    assert base['races']==5191 and base['hits']==362 and abs(base['roi']-96.59)<0.01 and base['zero']==532

    def qband(v, k=4):
        return pd.qcut(pd.Series(np.asarray(v,float)).rank(method='first'), k, labels=False).to_numpy()+1
    def roi_of(pay, n): return float(pay.sum()/(n*STAKE)*100) if n else np.nan
    def ex3(pay, n):
        ps=np.sort(pay)[::-1]; return float(ps[3:].sum()/((n-3)*STAKE)*100) if n>3 else np.nan
    SCORES={
        ('prev','hit','frozen_logit'):'prev_frozen_hit_logit',
        ('new','hit','p_raw'):'p_raw',
        ('new','hit','p_prereg_'+CH):'p_prereg',
        ('new','hit','p_layer_'+LAYC):'p_layer_cal',
        ('new','hit','p_platt_global'):'p_platt_global',
        ('new','hit','p_resid_layer_nfield'):'p_resid_layer_nfield',
        ('new','ev','ev_prereg'):'ev_prereg',
        ('new','ev','ev_layer_cal'):'ev_layer_cal',
        ('new','ev','ev_alt_payout'):'ev_alt_payout',
        ('new','pay','pred_pay'):'pred_pay',
    }
    def band_table(df, cuts):
        """cuts: overall = 全体の四分位 / within_layer = 層の中の四分位"""
        rows=[]
        for (scheme,target,model),c in SCORES.items():
            if cuts=='overall':
                qb=pd.Series(qband(df[c]), index=df.index)
            else:
                qb=pd.Series(np.nan,index=df.index)
                for L in LAYERS:
                    m=df.layer==L; qb[m]=qband(df.loc[m,c])
            for q in [1,2,3,4]:
                for L in ['全体']+LAYERS:
                    m=(qb==q)&((df.layer==L) if L!='全体' else True)
                    g=df[m]; n=len(g)
                    rows.append(dict(scheme=scheme,target=target,model=model,cut=cuts,layer=L,quartile=q,races=n,
                        mean_pred=round(float(g[c].mean()),4) if n else np.nan,
                        hit_rate=round(float(g.hit.mean()*100),2) if n else np.nan, hits=int(g.hit.sum()),
                        roi=round(roi_of(g.pay.values,n),2) if n else np.nan, zero_rate=round(float(g.zero.mean()*100),2) if n else np.nan,
                        mean_n_in=round(float(g.n_in.mean()),3) if n else np.nan, zero=int(g.zero.sum()),
                        roi_ex3=round(ex3(g.pay.values,n),2) if n>3 else np.nan,
                        mean_n_field=round(float(g.n_field.mean()),2) if n else np.nan,
                        share_age3=round(float((g.layer=='≤3歳').mean()*100),1) if n else np.nan))
        return pd.DataFrame(rows)
    T_over=band_table(R,'overall'); T_wl=band_table(R,'within_layer')
    save_csv('band_quartile_overall.csv', T_over); save_csv('band_quartile_within_layer.csv', T_wl)
    # 前回版の表との一致確認
    PB=pd.read_csv(f'{V}/confidence_redesign_20270101/confidence_band_performance.csv',encoding='utf-8-sig')
    PB=PB[(PB.scheme=='frozen')&(PB.target=='hit')&(PB.model=='logit')]
    mine=T_over[(T_over.model=='frozen_logit')]
    chk=PB.merge(mine,on=['layer','quartile'],suffixes=('_prev','_mine'))
    log('prev table reproduced', len(chk), bool((chk.hits_prev==chk.hits_mine).all() and (chk.races_prev==chk.races_mine).all() and np.allclose(chk.roi_prev, chk.roi_mine, atol=0.011)))

    # 水分帯・年
    def slice_table(df, by):
        rows=[]
        for (scheme,target,model),c in SCORES.items():
            if model not in ['frozen_logit','p_prereg_'+CH,'p_layer_'+LAYC,'ev_prereg','ev_layer_cal']: continue
            qb=pd.Series(qband(df[c]), index=df.index)
            for key,idx in df.groupby(by).groups.items():
                for q in [1,2,3,4]:
                    g=df.loc[idx][qb.loc[idx]==q]; n=len(g)
                    rows.append(dict(scheme=scheme,target=target,model=model,slice_by=by,slice=key,quartile=q,races=n,hits=int(g.hit.sum()),
                        hit_rate=round(float(g.hit.mean()*100),2) if n else np.nan, roi=round(roi_of(g.pay.values,n),2) if n else np.nan,
                        zero=int(g.zero.sum()), zero_rate=round(float(g.zero.mean()*100),2) if n else np.nan))
        return pd.DataFrame(rows)
    save_csv('band_quartile_by_moisture.csv', slice_table(R,'band'))
    save_csv('band_quartile_by_year.csv', slice_table(R,'year'))
    # 年×層
    rows=[]
    for (scheme,target,model),c in SCORES.items():
        if model not in ['frozen_logit','p_layer_'+LAYC,'ev_prereg']: continue
        for Y in [2024,2025,2026]:
            df=R[R.year==Y]
            qb=pd.Series(qband(df[c]), index=df.index)
            for q in [1,2,3,4]:
                for L in ['全体']+LAYERS:
                    g=df[(qb==q)&((df.layer==L) if L!='全体' else True)]; n=len(g)
                    rows.append(dict(model=model,year=Y,layer=L,quartile=q,races=n,hits=int(g.hit.sum()),hit_rate=round(float(g.hit.mean()*100),2) if n else np.nan,
                                     roi=round(roi_of(g.pay.values,n),2) if n else np.nan, zero=int(g.zero.sum())))
    YR=pd.DataFrame(rows); save_csv('band_quartile_by_year_layer.csv', YR)

    # ---------- 判別力・校正 ----------
    met=[]
    for (scheme,target,model),c in SCORES.items():
        v=R[c].values
        row=dict(model=model, auc_hit=round(auc(v,R.hit.values),4), spearman_score_hit=round(spear(v,R.hit.values),4))
        for L in LAYERS:
            m=(R.layer==L).values; row[f'auc_{L}']=round(auc(v[m],R.hit.values[m]),4)
        for Y in [2024,2025,2026]:
            m=(R.year==Y).values; row[f'auc_{Y}']=round(auc(v[m],R.hit.values[m]),4)
        if c.startswith('p_'):
            row['brier']=round(brier(v,R.hit.values),5); row['logloss']=round(logloss(v,R.hit.values),5)
            row['mean_pred']=round(float(v.mean()),4); row['actual']=round(float(R.hit.mean()),4)
            for L in LAYERS:
                m=(R.layer==L).values; row[f'mean_pred_{L}']=round(float(v[m].mean()),4); row[f'actual_{L}']=round(float(R.hit.values[m].mean()),4)
        met.append(row)
    MET=pd.DataFrame(met); save_csv('discrimination_metrics.csv', MET); log(MET.to_string())
    # 定数予測の Brier
    log('brier constant', round(float(np.mean((R.hit.mean()-R.hit.values)**2)),5))
    # 層・頭数との関係
    sep=[]
    for c in ['prev_frozen_hit_logit','p_raw','p_layer_cal','ev_prereg','pred_pay','p_resid_layer_nfield','rel_p_within_layer_pct']:
        sep.append(dict(score=c, spearman_n_field=round(spear(R[c],R.n_field),3),
                        auc_hit=round(auc(R[c].values,R.hit.values),4),
                        **{f'mean_{L}':round(float(R.loc[R.layer==L,c].mean()),4) for L in LAYERS}))
    SEP=pd.DataFrame(sep); save_csv('layer_field_separation.csv', SEP); log(SEP.to_string())
    # 校正表（十分位）
    cal_rows=[]
    for c in ['p_raw','p_prereg','p_layer_cal','p_platt_global']:
        for L in ['全体']+LAYERS:
            g=R if L=='全体' else R[R.layer==L]
            dec=pd.qcut(g[c].rank(method='first'), 10 if L!='重賞' else 4, labels=False)+1
            for dnum,gg in g.groupby(dec):
                cal_rows.append(dict(score=c,layer=L,bin=int(dnum),races=len(gg),mean_pred=round(float(gg[c].mean()),4),actual=round(float(gg.hit.mean()),4),hits=int(gg.hit.sum())))
    save_csv('calibration_bins.csv', pd.DataFrame(cal_rows))

    # ---------- 配当モデル ----------
    pay_rows=[]
    hitR=R.hit.values==1
    for t in ['hit_only','all']:
        for k in ['ridge','gbdt']:
            cc=f'lp_{t}_{k}'
            v=fin[cc].values[EV]
            row=dict(target=t, model=k, chosen=int(t==PT and k==PK),
                     spearman_hit_races=round(spear(v[hitR], np.log(R.pay.values[hitR])),4), n_hit=int(hitR.sum()),
                     spearman_all_vs_tri=round(spear(v, np.log(R.tri_pay.values)),4))
            for Y in [2024,2025,2026]:
                m=hitR&(R.year.values==Y); row[f'spearman_hit_{Y}']=round(spear(v[m], np.log(R.pay.values[m])),4); row[f'n_hit_{Y}']=int(m.sum())
            for L in LAYERS:
                m=hitR&(R.layer.values==L); row[f'spearman_hit_{L}']=round(spear(v[m], np.log(R.pay.values[m])),4); row[f'n_hit_{L}']=int(m.sum())
            pay_rows.append(row)
    # 参考: 頭数だけ、層だけ
    for c in ['n_field']:
        pay_rows.append(dict(target='ref', model=c, spearman_hit_races=round(spear(R[c].values[hitR], np.log(R.pay.values[hitR])),4)))
    PM=pd.DataFrame(pay_rows); save_csv('payout_model_forward.csv', PM); log(PM.to_string())
    # 配当の校正: 予想配当の四分位ごとに、的中レースの実際の平均払戻
    pc=[]
    for t,k,pv in [(PT,PK,pred_pay),(alt_t,'ridge',pred_pay_alt)]:
        qb=qband(pv)
        for q in [1,2,3,4]:
            for L in ['全体']+LAYERS:
                m=(qb==q)&((R.layer.values==L) if L!='全体' else True)
                mh=m&hitR
                pc.append(dict(target=t,model=k,layer=L,quartile=q,races=int(m.sum()),hits=int(mh.sum()),
                               mean_pred_pay=round(float(pv[m].mean()),0), mean_actual_pay_hit=round(float(R.pay.values[mh].mean()),0) if mh.sum() else np.nan,
                               median_actual_pay_hit=round(float(np.median(R.pay.values[mh])),0) if mh.sum() else np.nan,
                               mean_tri_pay_all=round(float(R.tri_pay.values[m].mean()),0),
                               roi=round(roi_of(R.pay.values[m], m.sum()),2)))
    PC=pd.DataFrame(pc); save_csv('payout_calibration_quartiles.csv', PC); log(PC.to_string())

    # ---------- 並び順の確認 ----------
    def mono(vals):
        vals=list(vals); return all(vals[i]<vals[i+1] for i in range(len(vals)-1))
    orows=[]
    for cuts,T in [('overall',T_over),('within_layer',T_wl)]:
        for model in T.model.unique():
            for L in ['全体']+LAYERS:
                g=T[(T.model==model)&(T.layer==L)].sort_values('quartile')
                orows.append(dict(cut=cuts,model=model,layer=L,roi_by_q=' / '.join(f'{x:.1f}' for x in g.roi), hit_rate_by_q=' / '.join(f'{x:.2f}' for x in g.hit_rate),
                                  hits_by_q=' / '.join(str(x) for x in g.hits),
                                  roi_monotone_up=mono(g.roi.values), hit_monotone_up=mono(g.hit_rate.values),
                                  spearman_q_roi=round(spear(g.quartile,g.roi),3), roi_q4_minus_q1=round(float(g.roi.values[-1]-g.roi.values[0]),2)))
    for Y in [2024,2025,2026]:
        for model in ['frozen_logit','p_layer_'+LAYC,'ev_prereg','ev_layer_cal']:
            for L in ['全体']+LAYERS:
                g=YR[(YR.model==model)&(YR.year==Y)&(YR.layer==L)].sort_values('quartile')
                orows.append(dict(cut=f'overall_year{Y}',model=model,layer=L,roi_by_q=' / '.join(f'{x:.1f}' for x in g.roi), hit_rate_by_q=' / '.join(f'{x:.2f}' for x in g.hit_rate),
                                  hits_by_q=' / '.join(str(x) for x in g.hits),
                                  roi_monotone_up=mono(g.roi.values), hit_monotone_up=mono(g.hit_rate.values),
                                  spearman_q_roi=round(spear(g.quartile,g.roi),3), roi_q4_minus_q1=round(float(g.roi.values[-1]-g.roi.values[0]),2)))
    OR=pd.DataFrame(orows); save_csv('ordering_check.csv', OR); log(OR.to_string())

    # ---------- 開催日ブートストラップ ----------
    rng=np.random.default_rng(0); B=2000
    days=R.date.values; ud=np.unique(days); idx_by={d:np.where(days==d)[0] for d in ud}
    bs_targets={}
    for model,c in [('ev_prereg','ev_prereg'),('ev_layer_cal','ev_layer_cal'),('p_layer_cal','p_layer_cal'),('prev_frozen','prev_frozen_hit_logit'),('pred_pay','pred_pay')]:
        bs_targets[model]=qband(R[c])
    wl_targets={}
    for model,c in [('ev_prereg','ev_prereg'),('p_layer_cal','p_layer_cal')]:
        qb=np.zeros(len(R),int)
        for L in LAYERS:
            m=(R.layer==L).values; qb[m]=qband(R[c].values[m])
        wl_targets[model]=qb
    stats={}; 
    def add(name, fn): stats[name]=fn
    pay=R.pay.values; hit=R.hit.values; lay=R.layer.values
    def roi_diff(qb, ii, L=None):
        m1=qb[ii]==1; m4=qb[ii]==4
        if L is not None: m1&=lay[ii]==L; m4&=lay[ii]==L
        if m1.sum()==0 or m4.sum()==0: return np.nan
        return pay[ii][m4].sum()/(m4.sum()*STAKE)*100 - pay[ii][m1].sum()/(m1.sum()*STAKE)*100
    fns={}
    for model,qb in bs_targets.items():
        for L in [None]+LAYERS:
            fns[f'{model} 全体四分位 Q4−Q1 回収率差pt'+(f' [{L}]' if L else '')]=(lambda qb,L: (lambda ii: roi_diff(qb,ii,L)))(qb,L)
    for model,qb in wl_targets.items():
        for L in [None]+LAYERS:
            fns[f'{model} 層内四分位 Q4−Q1 回収率差pt'+(f' [{L}]' if L else '')]=(lambda qb,L: (lambda ii: roi_diff(qb,ii,L)))(qb,L)
    lp=np.log(R.pay.values); tri=np.log(R.tri_pay.values)
    for t in ['hit_only','all']:
        for k in ['ridge','gbdt']:
            v=fin[f'lp_{t}_{k}'].values[EV]
            fns[f'配当モデル {t}/{k} 順位相関（的中レース）']=(lambda v: (lambda ii: spear(v[ii][hit[ii]==1], lp[ii][hit[ii]==1])))(v)
    for c in ['p_raw','p_layer_cal','prev_frozen_hit_logit','ev_prereg']:
        v=R[c].values
        fns[f'AUC的中 {c}']=(lambda v: (lambda ii: auc(v[ii], hit[ii])))(v)
    allidx=np.arange(len(R))
    point={k:f(allidx) for k,f in fns.items()}
    draws={k:[] for k in fns}
    for b in range(B):
        samp=rng.choice(ud,len(ud),replace=True); ii=np.concatenate([idx_by[d] for d in samp])
        for k,f in fns.items(): draws[k].append(f(ii))
    bs=[]
    for k in fns:
        a=np.array(draws[k],float); a=a[~np.isnan(a)]
        bs.append(dict(item=k, point=round(float(point[k]),4), lo95=round(float(np.percentile(a,2.5)),4), hi95=round(float(np.percentile(a,97.5)),4), p_le0=round(float((a<=0).mean()),4), n_days=len(ud), B=B))
    BS=pd.DataFrame(bs); save_csv('bootstrap_meeting_day.csv', BS); log(BS.to_string())
    # 帯ごとの回収率の区間
    rows=[]
    for model,qb in list(bs_targets.items())+[('ev_prereg_within_layer',wl_targets['ev_prereg'])]:
        for q in [1,2,3,4]:
            for L in ['全体']+LAYERS:
                vals=[]
                rs=np.random.default_rng(1)
                for b in range(1000):
                    samp=rs.choice(ud,len(ud),replace=True); ii=np.concatenate([idx_by[d] for d in samp])
                    m=(qb[ii]==q)&((lay[ii]==L) if L!='全体' else True)
                    vals.append(pay[ii][m].sum()/(m.sum()*STAKE)*100 if m.sum() else np.nan)
                m=(qb==q)&((lay==L) if L!='全体' else True)
                vals=np.array(vals,float); vals=vals[~np.isnan(vals)]
                rows.append(dict(model=model,layer=L,quartile=q,races=int(m.sum()),hits=int(hit[m].sum()),roi=round(roi_of(pay[m],m.sum()),2),
                                 lo95=round(float(np.percentile(vals,2.5)),2),hi95=round(float(np.percentile(vals,97.5)),2)))
    save_csv('bootstrap_band_roi.csv', pd.DataFrame(rows))
    dump('summary.json', dict(baseline=base, chosen_calibration=CH, layer_calibration_display=LAYC, payout=[PT,PK], smear=smear, finished=now()))
    open(os.path.join(OUT,'evaluate.log'),'w').write('\n'.join(LOG))
