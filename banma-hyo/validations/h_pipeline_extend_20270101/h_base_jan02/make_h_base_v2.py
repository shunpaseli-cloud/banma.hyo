import pandas as pd
B='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/h_base_jan02'; W='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2'
A=pd.read_csv(f'{B}/h_base_scores_20270102_age4flat_only.csv')
E=pd.read_csv(f'{W}/racecard/20270102/entries_20270102.csv')
rows=[A]
for rid,g in E.groupby('rid'):
    lay=g.layer.iloc[0]
    if rid in set(A.race_id): continue
    tag='重賞・対象外' if lay=='O_graded' else '≤3歳・未作成（凍結版との一致確認ができないため）'
    rows.append(pd.DataFrame(dict(race_id=rid, umaban=g.umaban.astype(int), 馬名=g['name'], 層=tag, score=None, rank=None)))
out=pd.concat(rows).sort_values(['race_id','umaban']); out.to_csv(f'{B}/h_base_scores_20270102.csv',index=False,encoding='utf-8-sig')
print(out.groupby('race_id').agg(層=('層','first'),n=('umaban','size'),scored=('score','count')).to_string())
