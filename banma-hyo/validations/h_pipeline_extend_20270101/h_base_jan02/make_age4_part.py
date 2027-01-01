import pandas as pd, json
W='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2'; B='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/h_base_jan02'
S=pd.read_csv(f'{W}/daily_20270102/age4flat_scores.csv'); M=json.load(open(f'{W}/daily_20270102/age4flat_scores.meta.json'))
E=pd.read_csv(f'{W}/racecard/20270102/entries_20270102.csv')
nm={(r.rid,int(r.umaban)):r['name'] for _,r in E.iterrows()}
lay={s['rid']:('≥4歳平場(カウントダウン平場)' if 'countdown' in s['layer'] else '≥4歳平場') for s in M['scored']}
out=pd.DataFrame(dict(race_id=S.レース, umaban=S.馬, 馬名=[nm[(a,int(b))] for a,b in zip(S.レース,S.馬)], 層=S.レース.map(lay), score=S.スコア, rank=S.順位))
out.sort_values(['race_id','rank']).to_csv(f'{B}/h_base_scores_20270102_age4flat_only.csv',index=False,encoding='utf-8-sig')
L=E.groupby('rid').agg(layer=('layer','first'),name=('race_name','first'),n=('umaban','size'))
print(L.to_string())
for rid,g in S.groupby('レース'): print(rid, g.BOXの3頭.iloc[0], len(g))
print(M['moisture'], M['skipped'])
