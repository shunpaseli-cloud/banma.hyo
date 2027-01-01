"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const S = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2/h2_lam1_shadow";
    const r = await shell({ command: `cd ${S}; cat selftest_lam1.json; python3 -c "
import pandas as pd; pd.set_option('display.width',250)
print(pd.read_csv('diff_vs_grokbot_races.csv').to_string(index=False))"; for d in 20261228 20261229 20261230 20270102; do python3 -c "
import json;m=json.load(open('shadow_out/$d/s0.5/boxes.json'))['meta'];print(m['date'],m['prod_dir'],m['prod_mode'],m['prod_saved_at'],m['races'],m['changed'],m['not_reproduced'])"; done` });
    console.log(r.stdout.slice(-5000), r.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
