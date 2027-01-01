import pandas as pd, json
pc=pd.read_csv('/home/workdir/banma-v2-rebuild/data_scraped/racecard_20270102.csv')
f=pd.read_csv('/home/workdir/banma-v2-rebuild/experiments/outputs/forward_features.csv.gz')
m=pc.merge(f[f.date=='2027-01-02'][['rid','umaban','horse','jockey','sled']],on=['rid','umaban'])
print(len(m),'jockey一致',int((m.jockey_x==m.jockey_y).sum()),'馬名一致',int((m.horse_x==m.horse_y).sum()),'橇一致',int((m.sled_weight==m.sled).sum()))
print(m[m.jockey_x!=m.jockey_y][['jockey_x','jockey_y']].drop_duplicates().to_string())
mm=json.load(open('/home/workdir/banma-v2-rebuild/experiments/outputs/forward_features_meta.json'))
print(mm['prev_bw_missing_with_prev'], mm['prev_bw_missing_rows'])
print(f.groupby('date').apply(lambda g: int(g.prev_moisture.isna().sum())).to_dict())
