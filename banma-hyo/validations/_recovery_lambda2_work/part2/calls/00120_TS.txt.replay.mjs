"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd,numpy as np
H=pd.read_pickle('A_horses.pkl'); F=pd.read_pickle('B_feat.pkl')
print(H.groupby(H.rid.str[:4]).sled.apply(lambda v: v.isna().mean()).round(3).to_dict())
print(F.groupby(F.rid.str[:4]).w_rel.apply(lambda v: v.isna().mean()).round(3).to_dict())
print(F[F.w_rel.isna()&F.sled_weight.notna()][['rid','age','sled_weight']].head())
"` });
    console.log(r.stdout, r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
