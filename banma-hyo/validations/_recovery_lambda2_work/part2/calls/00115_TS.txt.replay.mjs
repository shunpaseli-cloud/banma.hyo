"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/data_dig_lambda2/outputs; python3 -c "
import pandas as pd
d=pd.read_csv('d_status_history_v4.csv',usecols=['rid','umaban','post_status','post_status_raw','post_finish'])
print(d.post_status.value_counts(dropna=False).to_dict()); print(d[d.post_finish.isna()].post_status_raw.value_counts().head(10).to_dict())
"` });
    console.log(r.stdout.slice(0, 3000), r.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
