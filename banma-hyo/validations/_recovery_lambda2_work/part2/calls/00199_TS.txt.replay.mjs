"use strict";
(async () => {
    const { writeFile } = globalThis.__stub;
    const s = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階2: 気象庁の帯広の日別観測値（raw_etrn/ の保存ページ）から、現行の水分予測 v2（moisture_v2.py、読むだけ）と同じ式で
発走前の水分を作り、公式水分・既存の前日予測と比べる。
発走前の扱い（現行ロジックの作法に合わせた判断）:
 - 現行 stage1 は「1Rの前（朝）」に、前の開催日の最終レースの公式水分＋天気（当日分は予報）で出す。当日の観測値は使っていない。
   → 当日の日別観測（発走後の時間も含む）は使わない。当日分（P0・E0・RH0）は予報の代わりに「前日の観測値をそのまま当日とみなす（持続）」と
     「当日は降水0、E0・RH0は前日の値（乾）」の2通り。前日までの観測（前の開催日〜前日）はそのまま使う。
 - 現行 stage2 は「1Rの公式水分が出た後、2Rの発走前」に 2R以降をずらす。1Rの公式水分は2Rの発走前に公表されるので発走前データ。→ stage2 も作る。
 - 参考（発走前ではない）: 当日の実際の日別観測を入れた版（oracle）。上限の目安としてだけ出す。
 - 火曜をまたぐ（前の開催日の翌日〜当日に火曜がある）ときは現行どおり v1 の式を stage1 にする。前の開催が無い・天気が欠ける場合も v1。
ET0（蒸発散）は気象庁が出していないので、FAO-56 Penman-Monteith（日照時間から日射を推定、標高38m、風速は10m→2m換算）で計算した。
係数と季節補正は moisture_model_v2.json の値をそのまま使う（この係数は2023年1月〜2026年11月の Open-Meteo 天気で学習）。
気象庁の値と Open-Meteo の値の尺度差は、2023年1月〜12月の重なりで1次式の換算を作って当てた版（cal）と、当てない版（raw）を両方出す。
出力: s2_jma_daily.csv, s2_race_moisture.csv, s2_accuracy.csv, s2_weather_scale.csv"""
import os,glob,json,math,re
import numpy as np,pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/home/workdir/banma-hyo/validations'; B=V+'/baseline_backfill_2019_2022_lambda2'
CFG=json.load(open('/workspace/banma-moisture-v2-runtime/frontend/src/data/moisture_model_v2.json'))
OMW=json.load(open('/workspace/banma-moisture-v2-runtime/frontend/analysis/moisture_v2/training_weather_daily.json'))['days']
def num(x):
    s=str(x).strip()
    if s in ('--',''): return 0.0          # 降水「--」= 現象なし
    s=re.sub(r'[\\)\\]#\\*\\s]','',s)
    try: return float(s)
    except: return np.nan
rows=[]
for f in sorted(glob.glob(f'{OUT}/raw_etrn/daily_*.html')):
    ym=re.search(r'(\\d{4})(\\d{2})',os.path.basename(f)); y,m=int(ym[1]),int(ym[2])
    t=[x for x in pd.read_html(f) if x.shape[0]>=28][0]; t.columns=list(range(t.shape[1]))
    for _,r in t.iterrows():
        try: d=int(r[0])
        except: continue
        rows.append(dict(date=f'{y}-{m:02d}-{d:02d}',P=num(r[3]),T=num(r[6]) if str(r[6]).strip()!='--' else np.nan,Tmax=num(r[7]),Tmin=num(r[8]),RH=num(r[9]),U=num(r[11]),SUN=num(r[16])))
J=pd.DataFrame(rows).drop_duplicates('date').set_index('date').sort_index()
# FAO-56 ET0
LAT=math.radians(42.92); Z=38.0
Pa=101.3*((293-0.0065*Z)/293)**5.26; GAM=0.000665*Pa
def es(T): return 0.6108*np.exp(17.27*T/(T+237.3))
def et0(row,d):
    Tx,Tn,T,RH,U,SUN=row.Tmax,row.Tmin,row.T,row.RH,row.U,row.SUN
    if any(v!=v for v in (Tx,Tn,T,RH,U,SUN)): return np.nan
    J_=pd.Timestamp(d).dayofyear; dr=1+0.033*math.cos(2*math.pi*J_/365); dl=0.409*math.sin(2*math.pi*J_/365-1.39)
    ws=math.acos(-math.tan(LAT)*math.tan(dl)); Ra=24*60/math.pi*0.0820*dr*(ws*math.sin(LAT)*math.sin(dl)+math.cos(LAT)*math.cos(dl)*math.sin(ws))
    N=24/math.pi*ws; Rs=(0.25+0.5*min(SUN/N,1.0))*Ra; Rso=(0.75+2e-5*Z)*Ra
    e_s=(es(Tx)+es(Tn))/2; e_a=e_s*RH/100; D=4098*es(T)/(T+237.3)**2; u2=U*4.87/math.log(67.8*10-5.42)
    Rnl=4.903e-9*((Tx+273.16)**4+(Tn+273.16)**4)/2*(0.34-0.14*math.sqrt(max(e_a,0)))*(1.35*min(Rs/Rso,1.0)-0.35)
    Rn=0.77*Rs-Rnl
    return max(0.0,(0.408*D*Rn+GAM*900/(T+273)*u2*(e_s-e_a))/(D+GAM*(1+0.34*u2)))
J['E']=[et0(r,d) for d,r in J.iterrows()]
J.to_csv(f'{OUT}/s2_jma_daily.csv',encoding='utf-8-sig')
# 尺度の換算（2023年の重なりで1次式）
ov=[d for d in J.index if d in OMW and '2023-01-01'<=d<='2023-12-31']
sc=[]; CAL={}
for k,om in (('P','precipitation_sum'),('RH','relative_humidity_2m_mean'),('E','et0_fao_evapotranspiration')):
    a=J.loc[ov,k].values.astype(float); b=np.array([OMW[d][om] for d in ov],float); ok=np.isfinite(a)&np.isfinite(b)
    sl,ic=np.polyfit(a[ok],b[ok],1); CAL[k]=(sl,ic)
    al=[d for d in J.index if d in OMW]; a2=J.loc[al,k].values.astype(float); b2=np.array([OMW[d][om] for d in al],float); ok2=np.isfinite(a2)&np.isfinite(b2)
    sc.append(dict(var=k,fit_days_2023=int(ok.sum()),slope=round(sl,4),intercept=round(ic,4),corr_all_overlap=round(np.corrcoef(a2[ok2],b2[ok2])[0,1],3),mean_jma=round(a2[ok2].mean(),3),mean_openmeteo=round(b2[ok2].mean(),3)))
pd.DataFrame(sc).to_csv(f'{OUT}/s2_weather_scale.csv',index=False,encoding='utf-8-sig'); print(pd.DataFrame(sc).to_string(index=False))
def wxf(cal):
    tab={}
    for d,r in J.iterrows():
        v=dict(precipitation_sum=r.P,relative_humidity_2m_mean=r.RH,et0_fao_evapotranspiration=r.E)
        if cal:
            v=dict(precipitation_sum=max(0.0,CAL['P'][0]*r.P+CAL['P'][1]),relative_humidity_2m_mean=CAL['RH'][0]*r.RH+CAL['RH'][1],et0_fao_evapotranspiration=max(0.0,CAL['E'][0]*r.E+CAL['E'][1]))
        if all(isinstance(x,float) and math.isfinite(x) for x in v.values()): tab[d]=v
    return tab
def sh(d,k): return (pd.Timestamp(d)+pd.Timedelta(days=k)).strftime('%Y-%m-%d')
def crosses_tuesday(prev,t):
    a=pd.Timestamp(prev)+pd.Timedelta(days=1); b=pd.Timestamp(t)
    while a<=b:
        if a.weekday()==1: return True
        a+=pd.Timedelta(days=1)
    return False
def round01(v): return math.floor(max(.5,min(8,v))*10+.5)/10
COEF=CFG['coefficients']; FE=CFG['features']; SC=CFG['season_correction']['values']
def sg(t):
    m=int(t[5:7]); return 'winter_11_2' if m in (11,12,1,2) else 'summer_7_8' if m in (7,8) else 'other'
A=pd.read_pickle(f'{B}/A_races.pkl').sort_values(['date','race_no']).reset_index(drop=True)
days=sorted(A.date.unique()); lastm={}; firstm={}
for d,g in A.groupby('date'):
    v=g.dropna(subset=['moist']).sort_values('race_no'); lastm[d]=float(v.moist.iloc[-1]) if len(v) else np.nan
    r1=v[v.race_no==v.race_no.min()] if len(v) else v; firstm[d]=(int(r1.race_no.iloc[0]),float(r1.moist.iloc[0])) if len(v) else None
def day_model(t,prev,wx,mode):
    """mode: persist / dry / oracle。返り値: (stage1 関数 race_no->raw, 使った方式)"""
    def W(d):
        if d==t:
            if mode=='oracle': return wx.get(d)
            p=wx.get(sh(t,-1))
            if p is None: return None
            return dict(p,precipitation_sum=0.0) if mode=='dry' else p
        return wx.get(d)
    a=W(t); b,c=W(sh(t,-1)),W(sh(t,-2))
    v1=None
    if None not in (a,b,c): v1=2.330+.036*a['precipitation_sum']+.038*b['precipitation_sum']+.002*a['relative_humidity_2m_mean']-.132*sum(x['et0_fao_evapotranspiration'] for x in (a,b,c))
    pl=lastm.get(prev,np.nan) if prev else np.nan
    if prev is None or pl!=pl or crosses_tuesday(prev,t):
        return (lambda k: v1), ('v1_tuesday' if (prev and pl==pl) else 'v1_noprev')
    gap=(pd.Timestamp(t)-pd.Timestamp(prev)).days; btw=[W(sh(prev,k)) for k in range(1,gap)]; pv=W(prev)
    if a is None or pv is None or any(x is None for x in btw): return (lambda k: v1),'v1_missing_wx'
    f=dict(prev_last=pl,P0=a['precipitation_sum'],Pb=sum(x['precipitation_sum'] for x in btw),Pprev=pv['precipitation_sum'],E0=a['et0_fao_evapotranspiration'],
           Eb=sum(x['et0_fao_evapotranspiration'] for x in btw),RH0=a['relative_humidity_2m_mean'],long_gap=1.0 if gap>7 else 0.0)
    def s1(k):
        x=dict(f,race_k=float(k-1),race_k_x_P0=float(k-1)*f['P0'])
        return sum(cc*xx for cc,xx in zip(COEF,[1.0]+[x[q] for q in FE]))-SC[sg(t)]
    return s1,'v2'
out=[]
WX={'raw':wxf(False),'cal':wxf(True)}
for i,t in enumerate(days):
    prev=days[i-1] if i>0 else None
    g=A[A.date==t]
    res={}
    for sc_ in ('raw','cal'):
        for mode in ('persist','dry','oracle'):
            s1,how=day_model(t,prev,WX[sc_],mode); fr=firstm.get(t)
            r1raw=s1(fr[0]) if fr else None
            for _,r in g.iterrows():
                k=int(r.race_no); v=s1(k)
                res.setdefault(r.rid,{})[f's1_{sc_}_{mode}']=round01(v) if v is not None else np.nan
                if v is not None and r1raw is not None and fr and k>fr[0]: v2=v+(fr[1]-r1raw)
                else: v2=v
                res[r.rid][f's2_{sc_}_{mode}']=round01(v2) if v2 is not None else np.nan
                res[r.rid][f'how_{sc_}_{mode}']=how
    for _,r in g.iterrows(): out.append(dict(rid=r.rid,date=t,race_no=int(r.race_no),official=r.moist,lag=lastm.get(prev,np.nan) if prev else np.nan,**res[r.rid]))
M=pd.DataFrame(out)
M['prev_race']=M.official.shift(1)   # 直前レースの公式水分（既存 ≤3歳の est_moist と同じ定義。出走表順＝日付・R番号順）
M.loc[M.index[0],'prev_race']=1.6
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig').set_index('rid')
M['log_prevday']=M.rid.map(RD.pred_prevday_moisture); M['band_prevday_used']=M.rid.map(RD.prerace_moist)
M.to_csv(f'{OUT}/s2_race_moisture.csv',index=False,encoding='utf-8-sig')
def band(v): return np.where(v<1.8,0,np.where(v<3.0,1,2))
acc=[]
cols=['lag','prev_race']+[f'{s}_{c}_{m}' for s in ('s1','s2') for c in ('raw','cal') for m in ('persist','dry','oracle')]+['log_prevday','band_prevday_used']
for per,pm in (('2019〜2022年',(M.date<'2023-01-01')),('2023年〜2026年12月21日',(M.date>='2023-01-01')&(M.date<='2026-12-21')),('2024年〜2026年12月21日',(M.date>='2024-01-01')&(M.date<='2026-12-21'))):
    for c in cols:
        x=M[pm&M.official.notna()&M[c].notna()]
        if len(x)==0: continue
        e=x[c]-x.official
        acc.append(dict(period=per,moisture=c,races=len(x),mae=round(e.abs().mean(),3),bias=round(e.mean(),3),band3_agree=round((band(x[c].values)==band(x.official.values)).mean()*100,1),
            rain18_agree=round(((x[c]>=1.8)==(x.official>=1.8)).mean()*100,1),heavy30_agree=round(((x[c]>=3.0)==(x.official>=3.0)).mean()*100,1)))
AC=pd.DataFrame(acc); AC.to_csv(f'{OUT}/s2_accuracy.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250); print(AC.to_string(index=False))
print(M[[c for c in M.columns if c.startswith('how_cal_persist')]].value_counts().to_dict())
`;
    await writeFile({ path: O + "/s2_moisture.py", contents: s });
})().catch(e => { console.error("CELLERR", e && e.message); });
