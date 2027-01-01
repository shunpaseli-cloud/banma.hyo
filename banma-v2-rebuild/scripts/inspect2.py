import json
d=json.load(open('/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json'))
r=d['races'][-1]
print(r['canonical_id'], r['date'])
print(json.dumps(r['metadata'],ensure_ascii=False)[:1500])
h=r['horses'][0]
print(json.dumps({k:(v if not isinstance(v,(dict,list)) else str(v)[:80]) for k,v in h.items()},ensure_ascii=False)[:3000])
print(list(r['payouts'].keys()))
print(json.dumps(r['payouts'].get('trifecta', r['payouts'].get('exacta_trio')),ensure_ascii=False)[:400])
import collections
print(collections.Counter(x['date'][:4] for x in d['races']))
for p in ['/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2/official/obihiro_2026_12.json']:
    m=json.load(open(p)); print(type(m), list(m.keys())[:10] if isinstance(m,dict) else len(m))
    s=json.dumps(m,ensure_ascii=False); print(s[:2500])
