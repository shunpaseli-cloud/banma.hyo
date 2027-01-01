p='jockey_weekly_analysis.py'
s=open(p).read()
a='df["jockey"] = df["jockey_raw"].map(name_map)'
assert a in s
s=s.replace(a, 'name_map["竹ケ茉"] = "竹ケ原茉耶"\n' + a)
b='df["trainer_f"] = df["trainer"].fillna("欠損")'
assert b in s
fill = '''# 厩舎欠損（2026年12月4日11R の10頭）は同一馬の他出走の厩舎が一意なら補完
_tr = df.dropna(subset=["trainer"]).groupby("horse")["trainer"].agg(lambda s: s.mode().iloc[0] if s.nunique() == 1 else None)
filled = 0
for i in df.index[df.trainer.isna()]:
    v = _tr.get(df.at[i, "horse"])
    if isinstance(v, str):
        df.at[i, "trainer"] = v; filled += 1
summary_trainer_filled = filled
'''
s=s.replace(b, fill + b)
c='summary["trainer_missing_rides"] = int(df["trainer"].isna().sum())'
s=s.replace(c, c + '\nsummary["trainer_filled_from_same_horse"] = summary_trainer_filled')
open(p,'w').write(s)
print('patched')
