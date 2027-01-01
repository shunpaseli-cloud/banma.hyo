"use strict";
(async () => {
    const { writeFile, shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2";
    const s = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階1: 気象庁「過去の気象データ検索」の帯広（prec_no=20, block_no=47417）日別値ページを月ごとに取得して保存する。
公開ページだけ。アクセス間隔は3.5秒。保存済みの月は取りに行かない（再開可）。出力: raw_etrn/daily_YYYYMM.html, fetch_log.csv"""
import os,time,subprocess,datetime as dt
OUT=os.path.dirname(os.path.abspath(__file__)); R=f'{OUT}/raw_etrn'; os.makedirs(R,exist_ok=True)
U='https://www.data.jma.go.jp/stats/etrn/view/daily_s1.php?prec_no=20&block_no=47417&year={y}&month={m}&day=&view='
log=open(f'{OUT}/fetch_log.csv','a')
for y in range(2018,2027):
    for m in range(1,13):
        if (y,m)<(2018,12): continue
        p=f'{R}/daily_{y}{m:02d}.html'
        if os.path.exists(p) and os.path.getsize(p)>5000: continue
        u=U.format(y=y,m=m)
        r=subprocess.run(['curl','-s','-w','%{http_code}','-A','Mozilla/5.0 (banma-hyo research; 3.5s interval)',u],capture_output=True)
        body=r.stdout[:-3]; code=r.stdout[-3:].decode()
        if code=='200': open(p,'wb').write(body)
        log.write(f'{dt.datetime.now().isoformat()},{y}-{m:02d},{code},{len(body)},{u}\\n'); log.flush()
        time.sleep(3.5)
`;
    await writeFile({ path: O + "/s1_fetch_etrn.py", contents: s });
    const r = await shell({ command: `cd ${O} && nohup python3 s1_fetch_etrn.py > s1_fetch.out 2>&1 &
sleep 2; grep -n "moist\\|mb(\\|est_moist\\|own_moist" ${"/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2"}/stageB_features_v3.py | head -40; grep -n "own_moist\\|est_moist\\|subs_has\\|rain\\|heavy\\|'hi'\\|'r'" /home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2/stageC_scores_v5.py | head -30` });
    console.log(r.stdout.slice(-6000));
})().catch(e => { console.error("CELLERR", e && e.message); });
