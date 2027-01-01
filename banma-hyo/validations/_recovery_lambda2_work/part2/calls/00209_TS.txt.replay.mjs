"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const V = "/home/workdir/banma-hyo/validations";
    const r = await shell({ command: `cd ${V}/adjusted_time_salvage_20270101_lambda2; sed -n 1,60p report.md | cut -c1-300; head -2 time_features_hist2019.csv | cut -c1-600; python3 -c "
import pandas as pd;d=pd.read_csv('time_features_hist2019.csv');print(d.shape, d.columns.tolist()[:40]); print(d.rid.str[:4].value_counts().sort_index().to_dict())"`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-9000));
})().catch(e => { console.error("CELLERR", e && e.message); });
