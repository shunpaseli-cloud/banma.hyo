"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228 && python3 -c "
import pandas as pd;B=pd.read_csv('_baseline_race.csv');print(list(B.columns));g=B[B.layer=='重賞'];print(len(g));
for c in B.columns:
  if B[c].dtype==object and B[c].nunique()<30: print(c, g[c].value_counts().to_dict())
"; ls; grep -rn "graded" /home/workdir/banma-hyo/validations/feature29_importance_20261227/baseline_check.py | head`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-4000), r.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
