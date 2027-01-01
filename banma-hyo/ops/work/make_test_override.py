import json,subprocess,pathlib,sys
g=lambda ref,p: json.loads(subprocess.check_output(['git','-C','/workspace/banma-hyo/app','show',f'{ref}:{p}']))
A=g('24ca5ab','frontend/src/data/prediction_snapshot.json'); B=g('529d657','frontend/src/data/prediction_snapshot.json')
EA=g('24ca5ab','frontend/src/data/editorial_comments.json'); EB=g('529d657','frontend/src/data/editorial_comments.json')
a={r['race_id']:r for r in A['races']}; b={r['race_id']:r for r in B['races']}
races={}
for rid in [k for k in b if k.startswith('20270102')]:
  o={'box':[t['umaban'] for t in b[rid]['selection_meta']['top3']],'race_meta':b[rid]['selection_meta']['consensus_rain']}
  if a[rid]['selection_comment']!=b[rid]['selection_comment']: o['selection_comment']=b[rid]['selection_comment']
  if EA.get(rid)!=EB.get(rid): o['editorial']=EB[rid]
  races[rid]=o
mk=B['meta']['consensus_rain_20270102']
note=B['meta']['append_note'][len(A['meta']['append_note'])+1+len(B['meta']['generated_at_asia_tokyo'])+1:]
ov={'meta_key':'consensus_rain_20270102','meta_value':mk,'race_meta_key':'consensus_rain','append_note':note,'races':races}
pathlib.Path('/workspace/banma-hyo/ops/work/test_override_529d657.json').write_text(json.dumps(ov,ensure_ascii=False,indent=1))
print(B['meta']['generated_at_asia_tokyo'], B['meta']['version'])
