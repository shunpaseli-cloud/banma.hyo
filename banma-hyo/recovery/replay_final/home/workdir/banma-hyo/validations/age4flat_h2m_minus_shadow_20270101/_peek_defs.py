import json, zipfile, io, csv, glob, numpy as np, pandas as pd
E='/home/workdir/banma-hyo/validations/h_pipeline_extend_20270101'
print(glob.glob(E+'/official/cache/*')[:3])
j=json.load(open(E+'/official/obihiro_2026_11.json')); print(type(j), list(j.keys())[:5] if isinstance(j,dict) else len(j))
T=j if isinstance(j,dict) else {}
for k in T:
    v=T[k]; print(k, type(v), (v[0] if isinstance(v,list) and v else ''))
H=pd.read_pickle('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/horse_dataset.pkl')
F=pd.read_pickle('/home/workdir/banma-hyo/validations/age4flat_specific_features_20270101/_features_age4flat.pkl')
h=H[(H.rid=='20261220-R05')]
print(h[['horse','umaban','age','sled','sled_diff','prev_bw','prev_bw_change','prev_finish','prev_margin','days_since','last5_fs_std','class_up','class_drop','class_dir','layer','prev_layer']].to_string())
print(F[F.rid=='20261220-R05'].round(3).to_string())
