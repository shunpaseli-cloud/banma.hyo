# H2減点2種と≥4歳平場の斤量差見送り（2027年1月1日 13:21 JST）

既存の朝・夜のルーチンが呼ぶ ops/run_prod_prediction_save.sh と ops/run_shadow_settle.sh から、追加の影として実行される。ルーチン変更は不要。

- shadow_records/h2_penalty_s050/<YYYYMMDD>/：H2減点のみ、強さ0.5
- shadow_records/h2_penalty_s025/<YYYYMMDD>/：H2減点のみ、強さ0.25
- shadow_records/age4_wtdiff30_skip/<YYYYMMDD>/：本番記録の層が≥4歳平場で、朝の出走表 inputs/races.json のソリ重量の最大−最小が30kg超なら見送り。30kgちょうどは購入。

入力は shadow_records/prod/<YYYYMMDD>/。

精算台帳：
- shadow_records/settle/ledger.csv（レース単位、層つき）
- 各影の settle_ledger.csv
- shadow_records/settle/h2_layer_ledger.csv
- shadow_records/settle/age4_wtdiff30_skip_layer_ledger.csv

層別台帳は、後から確定したレースが増えた場合に新しいrevisionを追記する。同じ日・同じ影では最新のrevisionを使う。

変更前のコピー：
- ops/added_shadows_h2_20270101/originals/（作業開始前）
- ops/added_shadows_age4_wtdiff30_20270101/originals/（斤量差の影を追加する前）

試運転：
- shadow_records/_dryrun/added_shadows_h2_20270101/
- shadow_records/_dryrun/added_shadows_age4_wtdiff30_20270101/
  - synthetic_skip_test は斤量を人工的に変えた動作確認用で、実績ではない。
