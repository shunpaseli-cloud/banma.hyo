p='report.md'; s=open(p).read()
old="≥4歳平場（大半が `age4_pl`）と重賞（`graded_top3` 等）は別モデル（card_score_age4 / graded5 系）でBOXを決めるため、29特徴量を変えてもBOXは変わらない（実測でも≥4歳平場・重賞のΔは全て0）。"
new="≥4歳平場（大半が `age4_pl`）と重賞（`graded_top3` 等）のスコアは、このY層ウォークフォワードモデル（29特徴量＋追加7信号）の出力ではないため、本検証では29特徴量の寄与を切り出せず、スコアをベースラインのまま固定した（したがって≥4歳平場・重賞のΔは構造上すべて0）。≤3歳以外の `method=top3` も同様に固定した（下記）。"
assert old in s; s=s.replace(old,new); open(p,'w').write(s); print('fixed')
