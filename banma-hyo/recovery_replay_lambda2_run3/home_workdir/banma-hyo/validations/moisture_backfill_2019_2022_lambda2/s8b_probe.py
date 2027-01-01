import os,re,pandas as pd,numpy as np
OUT='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2'
src=open(f'{OUT}/stageD_evaluate_v4e.py',encoding='utf-8').read().split('# ---- 水分（発走前） ----')[0]
src='\n'.join(l for l in src.split('\n') if 'raise SystemExit' not in l)
G={'__file__':f'{OUT}/stageD_evaluate_v4e.py','__name__':'probe'}; exec(compile(src,'d','exec'),G)
AR=G['AR']; print(AR.columns.tolist() if hasattr(AR,'columns') else type(AR))
E=pd.read_csv('/workspace/banma_age4_graded_analysis/graded_walkforward_predictions.csv')
er=sorted(set(c.split(':')[0].replace('-','')+'-R%02d'%int(c.split(':')[2]) for c in E.canonical_id))
mine=sorted(r for r in AR.index if r>='20230430' and G['is_graded'](r))
print('mine',len(mine),'exist',len(er),'共通',len(set(mine)&set(er)))
ex=[r for r in mine if r not in er]; print('私だけ',len(ex)); 
for r in ex[:40]: print(r,AR.name.get(r),AR.kind.get(r))
print('既存だけ',[r for r in er if r not in mine])
