import json
m=json.load(open('/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2/official/obihiro_2026_12.json'))
print(m['counts']); print(json.dumps(m['tables']['horselist'][0],ensure_ascii=False)); print(json.dumps(m['tables']['payback'][0],ensure_ascii=False)[:1500])
m2=json.load(open('/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2/official/obihiro_2026_11.json'))
print(m2['calendar_dates'], m2['counts'])
