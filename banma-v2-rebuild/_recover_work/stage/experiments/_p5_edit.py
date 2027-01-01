p='/home/workdir/banma-v2-rebuild/experiments/rebuild_features.py'
s=open(p).read()
old='''    bw = pd.read_csv(OUT / "fwd_bw_20261228_30.csv")
'''
new='''    # 12月28日〜30日の公式馬体重: 公式成績表PDF（data_scraped、親エージェント取得）を優先、NAR成績ページ取得分で補う
    bw = pd.read_csv(OUT / "fwd_bw_20261228_30.csv")
    pdf = pd.read_csv(ROOT / "data_scraped/body_weight_20261228_20261230.csv")[["rid", "umaban", "body_weight_today"]]
    bw = bw.merge(pdf, on=["rid", "umaban"], how="outer")
    log("12月28日〜30日 馬体重: PDF", int(bw.body_weight_today.notna().sum()), "NAR", int(bw.bw_official.notna().sum()),
        "一致", int((bw.body_weight_today == bw.bw_official).sum()))
    bw["bw_official"] = bw.body_weight_today.fillna(bw.bw_official)
'''
assert old in s; s=s.replace(old,new,1)
open(p,'w').write(s)
