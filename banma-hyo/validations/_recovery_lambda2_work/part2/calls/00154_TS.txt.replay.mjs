"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/repo/frontend/src/data; python3 -c "
import json;g=json.load(open('grade_races.json'));print(g.keys()); print(g.get('name_keywords')); d=g.get('dates') or []; print(len(d), d[:3], d[-3:])"; python3 -c "
import pandas as pd;H=pd.read_pickle('/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2/A_horses.pkl');print(H.sex.value_counts().to_dict())"` });
    console.log(r.stdout.slice(-3000), r.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
