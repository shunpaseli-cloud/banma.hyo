"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { definition } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/adjusted_time_salvage_20270101_lambda2";
    const [r, d] = await Promise.all([
        shell({ command: `cat ${O}/run_partial_adoption.log | tail -5; ps aux | grep run_partial | grep -v grep | wc -l; head -3 /home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv; wc -l /home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv; python3 -c "
import pandas as pd;H=pd.read_pickle('/home/workdir/banma-hyo/validations/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl');print(list(H.columns));print(H[['horse','date','sled','moisture','layer','time_sec','status']].head(3))"` }),
        definition({ module: "bot/support", name: "checkSubscriptionUsage" })
    ]);
    console.log(r.stdout, r.stderr.slice(-500));
    console.log(d?.slice(0, 1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
