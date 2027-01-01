"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${O}; python3 -c "
import pandas as pd
R=pd.read_pickle('A_races.pkl'); print(R.groupby(R.date.str[:4]).moist.agg(['max','mean']).round(2).to_dict())
G=pd.read_csv('E_selection_grid.csv'); print(G[G.rule=='R3_H2減点'][['selection','cand','composite','hits','roi','zero']].to_string(index=False))
"` });
    console.log(r.stdout.slice(-4000));
})().catch(e => { console.error("CELLERR", e && e.message); });
