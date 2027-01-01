import json, zipfile, io, csv, glob, numpy as np, pandas as pd
E='/home/workdir/banma-hyo/validations/h_pipeline_extend_20270101'
z=sorted(glob.glob(E+'/official/*'))
print(z[:4])
zz=zipfile.ZipFile(z[0])
for n in zz.namelist():
    if 'horselist' in n:
        rows=list(csv.DictReader(io.StringIO(zz.read(n).decode('utf-8-sig')))); print(list(rows[0].keys())); print(rows[0])
H=pd.read_pickle('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/horse_dataset.pkl')
F=pd.read_pickle('/home/workdir/banma-hyo/validations/age4flat_specific_features_20270101/_features_age4flat.pkl')
h=H[(H.rid=='20261220-R05')]
print(h[['horse','umaban','age','sled','sled_diff','prev_bw','prev_bw_change','prev_finish','prev_margin','days_since','last5_fs_std','class_up','class_drop','class_dir','layer','prev_layer']].to_string())
print(F[F.rid=='20261220-R05'].to_string())
