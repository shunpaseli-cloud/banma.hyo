"use strict";
(async () => {
    const r5 = await shell({ command: `cd /home/workdir/banma-hyo/validations && head -2 missed_horse_profile_20270101/race_dataset.csv | cut -c1-600; cd adjusted_time_salvage_20270101_lambda2 && PYTHONDONTWRITEBYTECODE=1 timeout 600 python3 -c "
import sys,time;sys.path.insert(0,'../adjusted_time_salvage_20261228')
t=time.time()
from engine import Data,agg
import pandas as pd
D=Data();print('load',time.time()-t);t=time.time()
E=D.evaluate();print('eval',time.time()-t)
print(agg(E,E.hit>-1)); print(E.band.value_counts().to_dict(), E.method.value_counts().to_dict() if 'method' in E else '')
import collections;print(collections.Counter(r['rc']['method'] for r in D.RR))
B=pd.read_csv('../adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig');print((B.box.values==E.box.values).mean(), B.hit.sum(), B.zero.sum())
"`, block_until_ms: 600000 });
    console.log(r5.stdout, r5.stderr.slice(-2000));
})().catch(e => { console.error("CELLERR", e && e.message); });
