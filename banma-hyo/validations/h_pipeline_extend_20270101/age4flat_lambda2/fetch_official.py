#!/usr/bin/env python3
# 公式月次ZIP（keiba.go.jp、fetch_official_monthly.py と同じ取得元・同じ形式）を age4flat_lambda2/official/ に取得。既存キャッシュは触らない。
import sys, importlib.util, pathlib, json
OUT = pathlib.Path(__file__).resolve().parent / 'official'; OUT.mkdir(exist_ok=True); (OUT/'cache').mkdir(exist_ok=True)
spec = importlib.util.spec_from_file_location('fom', '/workspace/banma_confidence_backtest_2023_2026/fetch_official_monthly.py')
src = open(spec.origin).read().split("if __name__=='__main__':")[0]
g = {'__file__': str(OUT/'fetch_official_monthly.py')}; exec(compile(src, 'fom', 'exec'), g)
for a in sys.argv[1:]:
    y, m = map(int, a.split('-')); print(a, str(g['month'](y, m))[:300], flush=True)
