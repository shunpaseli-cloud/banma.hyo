import json,collections,ast
d=json.load(open('/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json'))
c=collections.Counter(); ex=[]
for r in d['races'][-300:]:
    for h in r['horses']:
        raw=h.get('raw_official_horse_record')
        if isinstance(raw,str):
            try: raw=ast.literal_eval(raw)
            except: raw={}
        w=str(raw.get('負担重量',''))
        c[w[:1] if not w[:1].isdigit() else 'digit']+=1
        if len(ex)<2: ex.append(raw)
print(c); print(ex[0])
print(json.dumps(d['races'][-1]['metadata'].get('published_prize_schedule_yen'),ensure_ascii=False))
