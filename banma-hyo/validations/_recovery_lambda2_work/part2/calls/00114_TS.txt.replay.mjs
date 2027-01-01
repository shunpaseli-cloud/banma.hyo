"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/data_dig_lambda2/outputs; head -1 d_status_history_v4.csv; python3 -c "
import pandas as pd
d=pd.read_csv('d_status_history_v4.csv',usecols=lambda c: c.startswith('post') or c in ('rid','umaban'))
print(d.columns.tolist()); 
for c in d.columns[2:]:
  if d[c].dtype==object: print(c, d[c].value_counts().head(8).to_dict())
"` });
    console.log(r.stdout.slice(0, 3000), r.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
