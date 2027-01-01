#!/usr/bin/env python3
# 復旧用: /workspace に残る公式成績（read-only）から、1頭1行の出走テーブルを作る。
import json, ast, re, unicodedata, sys, pandas as pd, numpy as np
CLEAN='/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json'
MON='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2/official/obihiro_2026_%02d.json'
OUT='/workspace/banma-v2-rebuild/data/base_runs_v2.pkl'
N=lambda s: unicodedata.normalize('NFKC', s or '').replace('\u3000',' ').strip()
def tsec(s):
    s=N(str(s or ''))
    if not s or s in ('nan','None'): return np.nan
    m=re.match(r'^(\d+):(\d+)\.(\d)$', s)
    if m: return int(m[1])*60+int(m[2])+int(m[3])/10
    m=re.match(r'^(\d)(\d\d)(\d)$', s)
    if m: return int(m[1])*60+int(m[2])+int(m[3])/10
    m=re.match(r'^(\d\d)(\d)$', s)
    if m: return int(m[1])+int(m[2])/10
    return np.nan
rows=[]; races=[]
def mk(h):
    raw=h.get('raw_official_horse_record')
    if isinstance(raw,str):
        try: raw=ast.literal_eval(raw)
        except Exception: raw={}
    return re.sub(r'[\d.\s]','',str((raw or {}).get('負担重量','')))
d=json.load(open(CLEAN))
for r in d['races']:
    if r.get('status')!='final': continue
    md=r['metadata']; date=r['date']; rn=int(r['race_no'])
    rid=date.replace('-','')+'-R%02d'%rn
    tri=r['payouts'].get('trifecta') or []
    races.append(dict(rid=rid,date=date,race_no=rn,race_name=N(md.get('race_name_csv_raw') or md.get('race_name_official')),
        cond=N(md.get('age_condition_raw') or ''), wcond=N(md.get('weight_condition') or ''), moisture=md.get('actual_moisture_pct'),
        tri_combo='-'.join(map(str,tri[0]['combination'])) if tri else '', tri_pay=sum(t['yen_per_100'] for t in tri) if tri else np.nan, n_tri=len(tri), prize1=(md.get('published_prize_schedule_yen') or {}).get('1')))
    for h in r['horses']:
        rows.append(dict(rid=rid,date=date,horse_no=h.get('horse_no'),gate=h.get('gate'),name=N(h.get('name')),birth=str(h.get('birth_date') or ''),
            finish=h.get('finish'),status=h.get('status'),starter=bool(h.get('actual_starter')),sled=h.get('sled_weight_kg'),bw=h.get('body_weight_kg'),
            sex=N(h.get('sex')),age=h.get('age'),jockey=N(h.get('jockey')),trainer=N(h.get('trainer')),time=tsec(h.get('finish_time_raw')),mark=mk(h)))
last_clean=max(x['date'] for x in races)
for mo in (11,12):
    m=json.load(open(MON%mo)); T=m['tables']
    pb={ (p['競走年月日'],int(p['レース番号'])):p for p in T['payback']}
    for rl in T['racelist']:
        date=rl['競走年月日']; ds=f'{date[:4]}-{date[4:6]}-{date[6:]}'
        if ds<=last_clean: continue
        rn=int(rl['レース番号']); rid=date+'-R%02d'%rn; p=pb.get((date,rn),{})
        combo='-'.join(p.get('３連単組番馬番%d'%i,'') for i in (1,2,3)) if p.get('３連単組番馬番1') else ''
        pay=float(str(p.get('３連単払戻金（円）','')).replace(',','') or 'nan') if p else np.nan
        cond=N(rl.get('条件','')); wc=cond.split(' ')[-1] if cond else ''
        cond2=' '.join(cond.split(' ')[:-1]) if ' ' in cond else cond
        try: mo_=float(rl.get('馬場') or 'nan')
        except: mo_=np.nan
        races.append(dict(rid=rid,date=ds,race_no=rn,race_name=N(rl['レース名']),cond=cond2,wcond=wc,moisture=mo_,tri_combo=combo,tri_pay=pay,n_tri=1 if combo else 0,prize1=float(rl.get('1着賞金(円)') or 'nan')))
    for h in T['horselist']:
        date=h['競走年月日']; ds=f'{date[:4]}-{date[4:6]}-{date[6:]}'
        if ds<=last_clean: continue
        rid=date+'-R%02d'%int(h['レース番号'])
        fin=N(h.get('着順','')); fin_i=int(fin) if fin.isdigit() else None
        sab=N(h.get('着差',''))
        starter = fin_i is not None or ('中止' in sab)
        try: bw=float(h.get('馬体重') or 'nan')
        except: bw=np.nan
        sled=float(re.sub(r'[^\d.]','',h.get('負担重量','')) or 'nan')
        rows.append(dict(rid=rid,date=ds,horse_no=int(h['馬番']),gate=int(h['枠番']),name=N(h['馬名']),birth=h.get('生年月日',''),
            finish=fin_i,status='finished' if fin_i else ('stopped' if '中止' in sab else 'scratched'),starter=starter,sled=sled,bw=bw,
            sex=N(h.get('性')),age=int(h.get('齢') or 0),jockey=N(h.get('騎手名')),trainer=N(h.get('調教師')),time=tsec(h.get('タイム')),mark=re.sub(r'[\d.\s]','',h.get('負担重量',''))))
R=pd.DataFrame(races).drop_duplicates('rid'); H=pd.DataFrame(rows)
H=H[H.rid.isin(R.rid)]
print('races',len(R),'rows',len(H),'starters',int(H.starter.sum()),R.date.min(),R.date.max())
print(R.groupby(R.date.str[:4]).size().to_dict())
print(H.status.value_counts().to_dict()); print(H.mark.value_counts().to_dict()); print(R.prize1.isna().mean())
pd.to_pickle({'races':R,'horses':H}, OUT)
