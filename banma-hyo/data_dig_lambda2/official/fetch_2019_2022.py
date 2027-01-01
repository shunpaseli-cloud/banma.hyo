#!/usr/bin/env python3
# 復旧用: keiba.go.jp 公式の月次ZIP（帯広ば）を2019〜2022年分取得。3秒以上の間隔、403/429で停止。既存ファイルは上書きしない。
import sys, pathlib, time, json
sys.path.insert(0,'/workspace/banma_confidence_backtest_2023_2026')
import fetch_official_monthly as F
O=pathlib.Path(__file__).resolve().parent
F.O=O; F.C=O/'cache'
orig=F.fetch
def fetch(url,p):
    if p.exists(): return p.read_bytes(),'cached'
    time.sleep(3.0); return orig(url,p)
F.fetch=fetch
res=[]; err=[]
for y in [2019,2020,2021,2022]:
    for m in range(1,13):
        if (O/f'obihiro_{y}_{m:02d}.json').exists(): continue
        try: res.append(F.month(y,m))
        except Exception as e: err.append((y,m,repr(e))); print('ERR',y,m,e,flush=True)
        if F.stop.is_set(): break
json.dump(dict(months=res,errors=err,finished=F.now()),open(O/f'manifest_{int(time.time())}.json','w'),ensure_ascii=False,indent=1)
print('DONE',len(res),err)
