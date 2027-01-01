import json, pandas as pd
rows=[]; rr=[]
d=json.load(open("/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json"))
for x in d['races']:
    rid=f"{x['date'].replace('-','')}-R{int(x['race_no']):02d}"
    m=x['metadata']
    rr.append(dict(rid=rid, post_time=m.get('post_time_JST'), weather_txt=m.get('weather'), race_name=m.get('race_name_official'),
                   race_cond=m.get('race_conditions_raw'), withdrawn=m.get('withdrawn_horses'), excluded=m.get('excluded_horses'),
                   meeting_day=m.get('meeting_day'), prize1=(m.get('published_prize_schedule_yen') or {}).get('1')))
    for h in x['horses']:
        raw=h.get('raw_official_horse_record') or {}
        rows.append(dict(rid=rid, umaban=h['horse_no'], gate=h.get('gate'), name=h['name'], status=h['status'], finish=h.get('finish'),
                         time_raw=h.get('finish_time_raw'), trainer=h.get('trainer'), margin_raw=raw.get('着差'),
                         sire=raw.get('父馬名'), actual_starter=h.get('actual_starter')))
H=pd.DataFrame(rows); Rr=pd.DataFrame(rr)
# later pdf results
res=json.load(open("../age3_gate2_prod_20261228/repo/frontend/src/data/results_from_pdf.json"))['races']
lr=[]
for rid, hs in res.items():
    for h in hs:
        lr.append(dict(rid=rid, umaban=h['umaban'], time_pdf=h.get('time'), finish_pdf=h.get('finish'), name_pdf=h.get('name'), gate_pdf=h.get('gate')))
L=pd.DataFrame(lr)
H.to_pickle("_aux_horses_audit.pkl"); Rr.to_pickle("_aux_races_audit.pkl"); L.to_pickle("_aux_horses_pdf.pkl")
print(H.shape, Rr.shape, L.shape, H.rid.nunique(), L.rid.nunique())
print(H.time_raw.value_counts().head(8)); print(H.margin_raw.value_counts().head(8))
print(L.time_pdf.head(5).tolist())
