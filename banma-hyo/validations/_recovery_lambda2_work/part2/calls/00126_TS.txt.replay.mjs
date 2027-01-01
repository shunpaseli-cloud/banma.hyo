"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const u = await checkSubscriptionUsage({});
    console.log(JSON.stringify(u).match(/\d+(\.\d+)?% used/)?.[0]);
    const r = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd
B=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv')[['rid','layer']]
R=pd.read_pickle('B_race_v3.pkl')[['rid','layer','kind','sub']]
M=B.merge(R,on='rid',suffixes=('_b','_r'))
print(pd.crosstab([M.layer_b],[M.layer_r,M.kind]))
print(pd.crosstab(M.layer_b,M['sub']))
"` });
    console.log(r.stdout, r.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
