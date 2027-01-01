"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd,numpy as np
b=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','umaban','pre_burden_raw','pre_sled_kg'])
print(b.groupby(b.rid.str[:4]).pre_sled_kg.apply(lambda v: v.isna().mean()).round(3).to_dict())
print(b[b.pre_sled_kg.isna()].pre_burden_raw.value_counts(dropna=False).head(8).to_dict())
H=pd.read_pickle('A_horses.pkl'); m=H.merge(b,on=['rid','umaban']); print(m[m.sled.isna()].status.value_counts().to_dict())
"` });
    console.log(r.stdout, r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
