# 11月8日〜12月30日の静的H点数（≤3歳: ラムダ h_static_y、≥4歳平場: ラムダ2 age4flat_lambda2）を1つのCSVに。重賞は静的Hを使わない（再建P4）。
import pandas as pd
from pathlib import Path
H = Path(__file__).resolve().parent
y = pd.read_csv(H/'h_static_y_20261101_20261230.csv'); y = y[y.date >= '2026-11-08']
r = pd.read_csv(H/'static_y_race_level_20261108_20261230.csv')[['rid', 'is_grade']]
y = y.merge(r, on='rid'); y = y[y.is_grade == 0]
y['h_rank'] = y.groupby('rid').score.rank(ascending=False, method='first').astype(int)
Y = pd.DataFrame(dict(date=y.date, race_id=y.rid, layer='≤3歳', umaban=y.umaban, score=y.score, h_rank=y.h_rank, in_box=y.in_box, moisture=y.moist_morning, model=y.model, source='h_static_y_frozen_20261107'))
a = pd.read_csv(H/'age4flat_lambda2/age4flat_scores_20261108_20261230.csv', encoding='utf-8-sig')
a['in_box'] = [int(str(u) in str(b).split('-')) for u, b in zip(a['馬'], a['BOXの3頭'])]
A = pd.DataFrame(dict(date=a['日付'], race_id=a['レース'], layer='≥4歳平場', umaban=a['馬'], score=a['スコア'], h_rank=a['順位'], in_box=a['in_box'],
                      moisture=a.get('水分_前日帯yhat'), model='O_H50+class_up(age4_pl)', source='h_static_age4_lambda2_frozen_nov'))
out = pd.concat([Y, A]).sort_values(['race_id', 'umaban'])
out.to_csv(H/'h_static_scores_20261108_20261230.csv', index=False)
print(out.groupby('layer').race_id.nunique().to_dict(), len(out), out.date.min(), out.date.max())
