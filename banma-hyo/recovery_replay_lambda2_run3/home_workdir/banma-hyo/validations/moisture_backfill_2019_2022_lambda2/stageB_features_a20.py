#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 段階9(c) 用の写し: stageB_*_a22.py の「a22」を「a20」、起点 2022-01-02 を 2020-01-02 に置き換えただけ（既存ファイルは上書きしない）
"""【a20版: 入力を2020年1月2日以降の開催だけに絞る（既存の学習記録と同じ履歴の始まり。2023年以降のレースの特徴量に使う）。それ以外は stageB_features_v3mb.py と同じ】
【水分差し替え版・est_moist を直前レースの公式水分に】baseline_backfill_2019_2022_lambda2 の同名スクリプトの写し。入力Aは元フォルダを読むだけ。
段階B v3（v1のそり重量の読み違い＝2023年以降で最大15%欠損を b の pre_sled_kg で補い、帯平均をNaN無視にした版。v1・v2出力は残す）: 発走前の特徴量（その開催日より前の結果だけで作る。同じ日の結果は日が終わってから履歴に入れる）。
- Y層用: 本番29特徴（validations/feature29_importance_20261227/build_features29.py と同じ定義）＋追加7信号（/workspace/banma_age_models/scripts/01_build_dataset.py と同じ定義）
- O層用: card F1 17特徴（/workspace/banma_card_horse_score_experiment/pipeline.py）＋R5_elo 2特徴（/workspace/banma_fieldlevel/scripts/fl_features.py、K=24, R0=1500）
代わりにしたもの: est_moist は「直前の開催日の最終レースの公式水分」（発走前に確定。本番の気象推定式は2019〜2022年の発走前予報が無い）。
出力: B_feat_v3mb.pkl（出走馬ごと）, B_race_v3mb.pkl（レースごと: 層・水分など）。既にあれば作り直さない。"""
import os, math, re, json, datetime as dt
from collections import defaultdict
import numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); SRC='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'
if os.path.exists(f'{OUT}/B_feat_v3mb_a20.pkl'): raise SystemExit('a20は済み')
R=pd.read_pickle(f'{SRC}/A_races.pkl'); H=pd.read_pickle(f'{SRC}/A_horses.pkl')
ST=pd.read_csv('/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/data_dig_lambda2/outputs/d_status_history_v4.csv',usecols=['rid','umaban','post_status'])
H=H.merge(ST,on=['rid','umaban'],how='left')
BS=pd.read_csv('/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','umaban','pre_sled_kg'])
H=H.merge(BS,on=['rid','umaban'],how='left'); H['sled']=H.pre_sled_kg.fillna(H.sled)
H['status2']=H.post_status.fillna(H.status)
H['starter']=H.status2.isin(['finished','dnf','disqualified'])
H['dnf']=H.status2.isin(['dnf','disqualified'])
R=R[R.date.astype(str)>='2020-01-02'].copy(); H=H[H.rid.isin(set(R.rid))].copy()
R=R.set_index('rid')
# 直前の開催日の最終レース公式水分（LAG）
days=sorted(R.date.unique()); lastm={}
for d,g in R.reset_index().groupby('date'):
    g=g.sort_values('race_no'); v=g.moist.dropna(); lastm[d]=float(v.iloc[-1]) if len(v) else np.nan
LAG={}; prev=np.nan
for d in days: LAG[d]=prev; prev=lastm[d] if np.isfinite(lastm[d]) else prev
R['lag_moist']=R.date.map(LAG)
# 水分差し替え: 既存 ≤3歳の est_moist と同じ「直前レースの公式水分」（同じ日の前のレース。1Rは前の開催日の最終レース。発走前に公表済み）
MM=pd.read_csv(f'{OUT}/s2_race_moisture.csv',encoding='utf-8-sig').set_index('rid')
R['est_new']=R.index.map(MM.prev_race)
# クラス（ctype=年齢区分、cval=小さいほど上）
FW=str.maketrans('０１２３４５６７８９ＡＢＣＤＥ－','0123456789ABCDE-')
def klass(name):
    s=str(name).translate(FW)
    m=re.search(r'(\d)歳(A|B|C|D|E)(\d)?(?:-(\d))?',s)
    if m: return f'{m.group(1)}歳', 'ABCDE'.index(m.group(2))*100+int(m.group(3) or 0)*10+int(m.group(4) or 0)
    if 'オープン' in s: return '4歳以上', 0
    m=re.search(r'(A|B|C|D)(\d)(?:-(\d))?',s)
    if m: return '4歳以上', ('ABCD'.index(m.group(1))+1)*100+int(m.group(2))*10+int(m.group(3) or 0)
    return None, None
ck=[klass(n) for n in R.name]; R['ctype']=[c[0] for c in ck]; R['cval']=[c[1] for c in ck]
LOWJ={'中山直樹','松本秀克','村上章'}
def fin_score(f,n): return 1-(f-1)/max(n-1,1)
def mb(m): return 0 if m<1.5 else 1 if m<3 else 2
hist=defaultdict(list); jk_hist=defaultdict(list); jk_cnt=defaultdict(int); scr=defaultdict(list)
elo=defaultdict(lambda:1500.0); fl_hist=defaultdict(list); class_last={}
rows=[]; rrows=[]
Hs=H.sort_values(['rid','umaban'])
byday=defaultdict(list)
for rid,g in Hs.groupby('rid',sort=True): byday[R.at[rid,'date']].append((rid,g))
for d in days:
    D=dt.date.fromisoformat(d); todays=[]
    for rid,g in byday.get(d,[]):
        st=g[g.starter]
        n=len(st)
        if n==0: continue
        rc=R.loc[rid]; mo=rc.est_new if np.isfinite(rc.est_new) else 1.6
        ages=st.age.values
        sub='pure_O' if (ages>=4).all() else ('pure_2' if (ages==2).all() else ('pure_3' if (ages==3).all() else ('mixed_3_4plus' if ((ages<=3).any() and (ages>=4).any()) else 'mixedY')))
        layer='≤3歳' if (ages<=3).any() else ('重賞' if rc.kind=='重賞' else '≥4歳平場')
        rrows.append(dict(rid=rid,date=d,layer=layer,sub=sub,n=n,moist_official=rc.moist,lag_moist=rc.lag_moist,kind=rc.kind,ctype=rc.ctype,cval=rc.cval,name=rc['name']))
        # 年齢帯ごとのそり平均（sled_rel_band と w_rel）
        band=np.where(ages<=3,'Y','O'); bm={b:np.nanmean(st.sled.values[band==b]) for b in set(band)}
        # R5_elo（出走馬内の相対）
        E=np.array([elo[k] for k in st.key]); 
        for j,h in enumerate(st.itertuples()):
            Hh=hist[h.key]; last=Hh[-1] if Hh else None
            ys=[q['y'] for q in Hh if q['y'] is not None]
            l5=ys[-5:]; m5=float(np.mean(l5)) if l5 else np.nan
            sj=[q['y'] for q in Hh if q['y'] is not None and h.jockey and q['jk']==h.jockey]
            sm=[q['y'] for q in Hh if q['y'] is not None and q['mb']==mb(mo)]
            sls=[q['sl'] for q in Hh[-3:] if q['sl']==q['sl']]
            sl=h.sled; bw=last['bw'] if last else np.nan
            has=len(sls)>0
            hw=[y==1 for y in ys]
            def streak(fl):
                s=0
                for f in reversed(fl):
                    if f: s+=1
                    else: break
                return s
            jw=[f==1 for f in jk_hist[h.jockey]] if h.jockey else []
            x=dict(rid=rid,umaban=int(h.umaban),key=h.key,name=h.name,age=h.age,jockey=h.jockey,finish=h.finish if h.status2=='finished' else np.nan,dnf=bool(h.dnf),
                est_moist=mo,sled_weight=sl,body_weight=bw,sex_male=float(h.sex=='牡'),sex_gelding=float(h.sex=='セ'),field=n,race_no=int(rid[-2:]),gate=h.gate,
                jockey_count=jk_cnt[h.jockey] if h.jockey else 0,horse_starts=len(ys),horse_prev_fin_mean=float(np.mean(ys)) if ys else 0.5,
                moist_x_body=mo*bw,moist_x_sled=mo*sl,body_x_sled=bw*sl,
                last5_fin_std=float(np.sqrt(np.mean([(v-m5)**2 for v in l5]))) if len(l5)>=2 else np.nan,last5_fin_mean=m5 if l5 else np.nan,
                same_jockey_n=len(sj),same_jockey_fin_mean=float(np.mean(sj)) if sj else np.nan,same_moist_bucket_n=len(sm),same_moist_bucket_fin_mean=float(np.mean(sm)) if sm else np.nan,
                sled_change_prev=sl-sls[-1] if has else np.nan,sled_change_vs_last3mean=sl-float(np.mean(sls)) if has else np.nan,
                horse_win_streak=streak(hw),horse_win_rate_10=(sum(hw[-10:])/len(hw[-10:])) if hw else np.nan,
                jockey_win_streak=streak(jw),jockey_win_rate_100=(sum(jw[-100:])/len(jw[-100:])) if jw else np.nan,is_grade=float(rc.kind=='重賞'),
                lowj=h.jockey in LOWJ, mem=h.name.replace(' ','').replace('　','')=='メムロボブサップ')
            # 追加7信号
            fl=[q for q in Hh]
            x['form_last1']=last['nf'] if last and last['nf'] is not None else np.nan
            x['form_slope']=x['form_last1']-x['last5_fin_mean'] if np.isfinite(x['form_last1']) and np.isfinite(x['last5_fin_mean']) else np.nan
            t3=0
            for q in reversed(Hh):
                if q['top3']: t3+=1
                else: break
            x['top3_streak']=float(t3)
            pc=class_last.get(h.key); cu=cd=np.nan
            if pc and rc.ctype and pc[0]==rc.ctype and pc[1] is not None and rc.cval==rc.cval and rc.cval is not None:
                cu,cd=(1.0,0.0) if rc.cval<pc[1] else ((0.0,1.0) if rc.cval>pc[1] else (0.0,0.0))
            x['class_up']=cu; x['class_down']=cd
            x['wet_x_class_up']=np.nan if cu!=cu else float(mo>=1.8 and cu==1.0)
            x['sled_rel_band']=sl-bm[band[j]]
            # O層 card F1
            same=st.sled.values[band==band[j]]
            x['w_rel']=sl-np.nanmean(same); x['w_delta_prev']=(sl-last['sl']) if last and last['sl']==last['sl'] else 0.0
            t3w=[q['sl'] for q in Hh if q['top3']]
            x['w_minus_best_top3']=(sl-max(t3w)) if t3w else 0.0; x['best_top3_missing']=0.0 if t3w else 1.0
            x['female']=float(h.sex=='牝')
            try: bd=dt.date(int(h.birth[:4]),int(h.birth[4:6]),int(h.birth[6:8])); x['age_months']=(D-bd).days/30.44
            except Exception: x['age_months']=h.age*12.0
            nfs=[q['nfc'] for q in Hh]
            x['c_form_last1']=nfs[-1] if nfs else 0.5; x['form_avg3']=float(np.mean(nfs[-3:])) if nfs else 0.5
            l5h=Hh[-5:]; k=len(l5h)
            x['win_rate5']=(sum(q['win'] for q in l5h)+0.24)/(k+2); x['top3_rate5']=(sum(q['top3'] for q in l5h)+0.7)/(k+2)
            x['log_starts']=math.log1p(len(Hh)); x['log_days_since']=math.log1p(min((D-dt.date.fromisoformat(last['date'])).days,365)) if last else math.log1p(365)
            x['no_history']=0.0 if Hh else 1.0; x['last_dnf']=1.0 if (last and last['dnf']) else 0.0
            if last and rc.ctype and last['ctype']==rc.ctype and last['cval'] is not None and rc.cval is not None: x['class_change']=rc.cval-last['cval']; x['class_unknown_or_switch']=0.0
            else: x['class_change']=0.0; x['class_unknown_or_switch']=1.0
            x['scratch_hist']=math.log1p(sum(1 for s in scr[h.key] if (D-dt.date.fromisoformat(s)).days<=180))
            o=np.delete(E,j); x['elo_0']=(E[j]-o.mean())/100 if len(o) else 0.0; x['elo_1']=(E[j]-np.sort(o)[::-1][:3].mean())/100 if len(o) else 0.0
            rows.append(x)
        todays.append((rid,st,n,mo,rc))
    # 日が終わってから履歴を更新
    newelo={}
    for rid,st,n,mo,rc in todays:
        rk=np.array([n+1 if (h.dnf or h.finish!=h.finish) else h.finish for h in st.itertuples()],float)
        Rr=np.array([elo[k] for k in st.key])
        for i,h in enumerate(st.itertuples()):
            if n>=2:
                oth=np.arange(n)!=i; S=(np.sum(rk[oth]>rk[i])+0.5*np.sum(rk[oth]==rk[i]))/(n-1); Ee=np.mean(1/(1+10**((Rr[oth]-Rr[i])/400)))
                newelo[h.key]=Rr[i]+24.0*(S-Ee)
            fin_ok=h.status2=='finished' and h.finish==h.finish
            y=fin_score(h.finish,n) if fin_ok else None
            dnf=not fin_ok
            hist[h.key].append(dict(date=rc.date,y=y,jk=h.jockey,mb=mb(mo),sl=h.sled,bw=h.body_weight,nf=((n-h.finish)/(n-1) if n>1 else 0.5) if fin_ok else None,
                nfc=1.0 if dnf else (h.finish-1)/(n-1) if n>1 else 0.5,win=int(fin_ok and h.finish==1),top3=int(fin_ok and h.finish<=3),ctype=rc.ctype,cval=rc.cval,dnf=dnf))
            if h.jockey:
                jk_cnt[h.jockey]+=1
                if fin_ok: jk_hist[h.jockey].append(h.finish)
            class_last[h.key]=(rc.ctype,rc.cval)
    elo.update(newelo)
    for rid,g in byday.get(d,[]):
        for h in g[g.status2.isin(['scratch','excluded'])].itertuples(): scr[h.key].append(d)
F=pd.DataFrame(rows); RR=pd.DataFrame(rrows)
F.to_pickle(f'{OUT}/B_feat_v3mb_a20.pkl'); RR.to_pickle(f'{OUT}/B_race_v3mb_a20.pkl')
print(F.shape, RR.shape); print(RR.groupby([RR.date.str[:4],'layer']).size().unstack())
