# prod_full_config_2026_20270101

本番構成（A: 実際の公開形、B: H土台の静的基準）を2026年で通しバックテスト。結論と表は report.md。
- build_A_v2.py: 本番の graded_p4_apply.py / consensus_rain_apply.py を過去日に dryrun で回す
- analyze.py: 構成A・B・H・本番アプリの集計（--h-ext で11月8日以降の延長Hを差し込んで再集計）
- out_v2/: 集計結果
