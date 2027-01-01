"use strict";
(async () => {
    const r3 = await shell({ command: `cd /home/workdir/banma-hyo/data_dig_lambda2 && sed -n 40,58p README_v4.md; grep -rn "174的中\\|113.20" README*.md | head -5; cd /home/workdir/banma-hyo/validations && python3 -c "
import pandas as pd
B=pd.read_csv('adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
for a,b in [('2024-01-01','2026-12-31'),('2023-01-01','2026-12-31'),('2023-01-01','2023-12-31')]:
    x=B[(B.date>=a)&(B.date<=b)&(B.layer=='≤3歳')]; print(a,b,len(x),x.hit.sum(),round(x.pay.sum()/(600*len(x))*100,2),x.zero.sum())
"` });
    console.log(r3.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
