p='/home/workdir/banma-v2-rebuild/experiments/rebuild_features.py'
s=open(p).read()
old1='''    f["moisture"] = np.nan       # 発走後の公式水分は使わない
    f["band"] = np.nan
'''
new1='''    # 水分（2027年1月1日 ユーザー判断）: レース後公表の公式水分は、後続レースから見た「前走の水分」「前開催日の平均水分」にだけ使う。
    # 当該レース自身の水分は特徴量に使わない（モデル入力に当該レース水分の列は無い）。同日1つ前レースの水分は finalize で欠損にする。
    mo = res.groupby("rid").official_moisture_pct_postrace.first()
    f["moisture"] = f.rid.map(mo).astype(float)
    f["band"] = f.moisture.map(lambda x: np.nan if pd.isna(x) else "dry" if x < 1.5 else "mid" if x < 1.8 else "wet" if x < 3.0 else "heavy")
'''
assert old1 in s; s=s.replace(old1,new1,1)
old2='''    R["moist_prev_race_same_day"] = R.groupby("date").moisture.shift(1)
'''
new2='''    R["moist_prev_race_same_day"] = R.groupby("date").moisture.shift(1)
    # 同日1つ前レースの水分は、当日中の公表が未確認のため前向き期間では使わない
    R.loc[R.date >= FWD_START, "moist_prev_race_same_day"] = np.nan
'''
assert old2 in s; s=s.replace(old2,new2,1)
s=s.replace('"""Phase 5: 固定候補','"""Phase 5（v2: 水分の扱いを変更）: 固定候補',1)
s=s.replace("- official_moisture_pct_postrace は使わない → 前向き期間のレースの水分・水分帯は欠損。","- v2: official_moisture_pct_postrace は後続レースの「前走の水分」「前開催日の平均水分」にだけ使う。同日1つ前レースの水分は欠損のまま（v1 は全水分を欠損）。",1)
open(p,'w').write(s)
