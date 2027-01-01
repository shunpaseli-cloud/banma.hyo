import sys, json, pandas as pd, importlib.util
sys.path.insert(0,'/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2'); import age4flat_daily as AD
sp = importlib.util.spec_from_file_location("RC", "/workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot/fetch_racecard_kit.py"); RC = importlib.util.module_from_spec(sp); sp.loader.exec_module(RC)
kws=RC.grade_keywords()
ALL,_,_,_=AD.load_history(AD.DEFAULT_OFFICIAL); nm={r['rid']:r['name'] for r in ALL}
KR=pd.read_csv('/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv')
KR['name']=KR.rid.map(nm); KR['cd']=KR.name.fillna('').map(AD.is_countdown); KR['g']=KR.name.fillna('').map(lambda n: RC.is_graded(n,kws))
print(pd.crosstab(KR.layer,[KR.cd,KR.g]))
print(KR[KR.cd][['rid','layer','name']].tail(5).to_string())
new=[r for r in ALL if r['date']>='2026-11-08']
print('new countdown', [(r['rid'],r['name'],min(h['age'] for h in r['horses'])) for r in new if AD.is_countdown(r['name'])])
print('new graded', [(r['rid'],r['name']) for r in new if RC.is_graded(r['name'],kws)])
