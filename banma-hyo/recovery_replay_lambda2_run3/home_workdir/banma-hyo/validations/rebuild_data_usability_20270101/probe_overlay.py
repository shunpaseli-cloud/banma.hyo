
import pandas as pd, numpy as np, ast
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 400); pd.set_option('display.max_columns', 40)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
V='/home/workdir/banma-hyo/validations/'
h=pd.read_pickle(V+'missed_horse_profile_20270101/horse_dataset.pkl')
R=pd.read_csv(V+'fourth_horse_addon_20270101/race_base_outcomes.csv')
p4=pd.read_csv('/home/workdir/banma-v2-rebuild/share_for_lambda/phase4_time_components.csv.gz')
h=h.drop(columns=[c for c in ['pt_prev_margin','pt_best3_margin','pt_prev_time','pt_best3_time','prev_start_moisture','prev_start_sled','red_kg'] if c in h.columns])
h=h.merge(p4.drop(columns=['date','layer','horse']),on=['rid','umaban'],how='left')
print(h.score.describe().to_dict())
# production box reproduction from score: baseline uses score desc + mem forced?
base=pd.read_csv(V+'adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
top=h.sort_values(['rid','score','umaban'],ascending=[True,False,True]).groupby('rid').head(3).groupby('rid').umaban.apply(lambda s: '-'.join(str(x) for x in sorted(s)))
bb=base.set_index('rid').box.astype(str).apply(lambda x: '-'.join(str(int(v)) for v in sorted(int(t) for t in x.split('-'))))
print('score top3 == baseline box', (top.reindex(bb.index)==bb).mean())
h['mem_flag']=h.mem.astype(bool) if 'mem' in h else False
print('mem count', h.mem_flag.sum() if 'mem' in h else 'no mem')
