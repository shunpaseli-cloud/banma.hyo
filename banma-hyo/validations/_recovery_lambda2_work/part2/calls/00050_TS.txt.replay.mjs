"use strict";
(async () => {
    const r10 = await shell({ command: `cd ${O}/verify && python3 -c "
import pandas as pd; R=pd.read_csv('verify_summary.csv'); print(R.columns.tolist()); print(R[['ver','date','card','expected','got','match']].to_string()); print(R.error.dropna().head(3).tolist() if 'error' in R else '')"` });
    console.log(r10.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
