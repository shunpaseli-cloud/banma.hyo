"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations; ls jockey_penalty_prod_20261227 retrain_prevweight_jockey_20261228; python3 -c "
import pandas as pd
d=pd.read_csv('jockey_penalty_prod_20261227/replay_horse_scores.csv',encoding='utf-8-sig')
print(d.columns.tolist()); print(d.groupby(['method','source']).race_id.nunique())
print(d.date.min(), d.date.max())
"; echo; cat /workspace/banma_age_models/NOTES.md | head -120` });
    console.log(r.stdout.slice(0, 14000), r.stderr.slice(-1000));
})().catch(e => { console.error("CELLERR", e && e.message); });
