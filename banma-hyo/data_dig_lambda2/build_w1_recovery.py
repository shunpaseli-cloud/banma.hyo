#!/usr/bin/env python3
# 復旧: 発走の20分以上前で最新の10分値（気象庁 帯広）を各レースに付ける。基準期間（2023年1月2日〜2026年12月21日）。
import os, sys, re, json, html as H
import pandas as pd
DD='/workspace/banma-hyo/data_dig_lambda2'; RAW=DD+'/raw_jma10min'
rm=pd.read_csv(DD+'/outputs/races_moisture_payout_2019_2026_recovery.csv')
rm=rm.rename(columns={'発走時刻':'start_time'})
rm=rm[(rm.date>='2023-01-02')&(rm.date<='2026-12-21')]
def num(s):
    s=s.strip()
    if s=='--': return 0.0  # 気象庁の「--」は現象なし
    s=s.replace(')','').replace(']','').replace(' ','')
    try: return float(s)
    except: return None
def parse(p):
    t=open(p,encoding='utf-8',errors='replace').read()
    rows=re.findall(r'<tr class="mtx"[^>]*>(.*?)</tr>',t,re.S); out=[]
    for r in rows:
        c=[H.unescape(re.sub('<[^>]+>','',x)).strip() for x in re.findall(r'<td[^>]*>(.*?)</td>',r,re.S)]
        if len(c)<11 or not re.match(r'\d\d:\d\d',c[0]): continue
        hh,mm=map(int,c[0].split(':'))
        out.append(dict(tmin=hh*60+mm,pressure_local=num(c[1]),pressure_sea=num(c[2]),precip_10min=num(c[3]),temp=num(c[4]),humidity=num(c[5]),wind_speed=num(c[6]),wind_dir=c[7],gust=num(c[8]),gust_dir=c[9],sunshine_min=num(c[10])))
    return out
cache={}; res=[]
for r in rm.itertuples():
    d=r.rid[:8]; p=f'{RAW}/10min_{d}.html'
    if d not in cache: cache[d]=parse(p) if os.path.exists(p) else None
    obs=cache[d]; st=str(int(r.start_time)).zfill(4) if pd.notna(r.start_time) else None
    row=dict(rid=r.rid,date=r.date,start_time=st)
    if obs and st:
        lim=int(st[:2])*60+int(st[2:])-20
        c=[o for o in obs if o['tmin']<=lim and o['temp'] is not None]
        if c:
            o=c[-1]; row.update({f'pre_jma10_{k}':v for k,v in o.items() if k!='tmin'}); row['pre_jma10_obs_time']=f"{o['tmin']//60:02d}:{o['tmin']%60:02d}"
    res.append(row)
df=pd.DataFrame(res); p=DD+'/outputs/w1_race_weather_prerace_jma10min_v3.csv'
if os.path.exists(p): sys.exit('exists')
df.to_csv(p,index=False)
cov=df['pre_jma10_temp'].notna().mean() if 'pre_jma10_temp' in df else 0
print('races',len(df),'coverage temp',round(cov*100,2),'humidity',round(df.get('pre_jma10_humidity',pd.Series(dtype=float)).notna().mean()*100,2),'days fetched',sum(v is not None for v in cache.values()),'/',len(cache))
