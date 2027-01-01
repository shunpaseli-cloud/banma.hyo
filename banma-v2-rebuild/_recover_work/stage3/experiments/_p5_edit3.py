p='/home/workdir/banma-v2-rebuild/experiments/run_forward_eval.py'
s=open(p).read()
old='''    # ---- 1月2日の予測上位3頭'''
new='''    # ---- 本番 H_prev_all3 との比較（data_ro/prod_scores_*/ があれば）
    import prod_compare as PC
    pb, notes = PC.load_prod_boxes()
    if pb is None:
        print("本番比較: data_ro/prod_scores_*/ に本番スコアが無いため、本番との比較はしない。")
    else:
        common = sorted(set(pb.rid) & set(j.rid))
        jp = E.judge(races[races.rid.isin(common)], pb[pb.rid.isin(common)])
        jm = j[j.rid.isin(common)]
        sp = E.summarize(jp, by_layer=True, boot=True).assign(モデル="H_prev_all3（本番）")
        sm = E.summarize(jm, by_layer=True, boot=True).assign(モデル="P4_layer_rule")
        cmp_ = pd.concat([sm, sp], ignore_index=True)
        cmp_.to_csv(OUT / "forward_vs_prod_summary.csv", index=False, encoding="utf-8-sig", float_format="%.2f")
        both = jm[["rid", "date", "layer", "box", "hit", "pay", "zero", "k_placed"]].merge(
            jp[["rid", "box", "hit", "pay", "zero", "k_placed"]], on="rid", suffixes=("_model", "_prod"))
        both.to_csv(OUT / "forward_vs_prod_races.csv", index=False, encoding="utf-8-sig")
        print("本番比較 対象R", len(common), "BOX完全一致", int((both.box_model == both.box_prod).sum()))
        print(cmp_[["モデル", "層", "対象R", "的中数", "的中率%", "参考回収率%", "0頭絡み"]].to_string())
        for f, t in notes:
            print("注記:", f); print(t[:3000])

    # ---- 1月2日の予測上位3頭'''
assert old in s; s=s.replace(old,new,1)
s=s.replace("注意: 12月28日以降の本番 H_prev_all3 スコアは無いので、本番との比較はしない。","本番比較: data_ro/prod_scores_*/ に本番 H_prev_all3 のスコアがあれば、同じ判定で採点して並べる（prod_compare.py）。無ければ比較しない。",1)
open(p,'w').write(s)
