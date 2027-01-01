#!/usr/bin/env python3
# 復旧: 気象庁「過去の気象データ検索」10分ごとの値（帯広 prec_no=20 block_no=47417）を開催日ごとに取得。3秒間隔、403/429で停止、取得済みは再取得しない。
import json, os, sys, time, urllib.request, urllib.error, datetime, glob
DD='/workspace/banma-hyo/data_dig_lambda2'; RAW=DD+'/raw_jma10min'; os.makedirs(RAW,exist_ok=True)
sys.path.insert(0,DD); 
srcs=sorted(glob.glob('/workspace/banma_confidence_backtest_2023_2026/obihiro_2023_*.json')+glob.glob('/workspace/banma_relative_weight_2024_2025/obihiro_202[45]_*.json')+[f'/workspace/banma_confidence_backtest_2023_2026/obihiro_2026_{m:02d}.json' for m in range(1,11)]+glob.glob('/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2/official/obihiro_2026_1[12].json'))
dates=set()
for p in srcs:
    for r in json.load(open(p))['tables']['racelist']: dates.add(r['競走年月日'])
dates=sorted(d for d in dates if '20230102'<=d<='20261221')
log=open(DD+'/raw_jma10min/_fetch_log.jsonl','a')
print('dates',len(dates),flush=True)
for d in dates+dates:
    p=f'{RAW}/10min_{d}.html'
    if os.path.exists(p): continue
    u=f'https://www.data.jma.go.jp/stats/etrn/view/10min_s1.php?prec_no=20&block_no=47417&year={int(d[:4])}&month={int(d[4:6])}&day={int(d[6:])}&view=p1'
    time.sleep(3.0)
    try:
        with urllib.request.urlopen(u,timeout=45) as r: b=r.read()
    except urllib.error.HTTPError as e:
        print('HTTP',e.code,d,flush=True)
        if e.code in (403,429): break
        continue
    except Exception as e:
        print('ERR',d,repr(e),flush=True); time.sleep(10); continue
    open(p+'.tmp','wb').write(b); os.replace(p+'.tmp',p)
    log.write(json.dumps(dict(date=d,url=u,retrieved_at_jst=datetime.datetime.now().astimezone().isoformat(),bytes=len(b)))+'\n'); log.flush()
print('DONE',flush=True)
