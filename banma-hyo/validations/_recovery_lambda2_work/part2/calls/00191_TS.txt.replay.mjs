"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd ${O}; cat s1_fetch.out; tail -2 fetch_log.csv; ls raw_etrn | wc -l; python3 - <<'EOF'
import pandas as pd,glob
f=sorted(glob.glob('raw_etrn/*.html'))[0]; print(f)
t=pd.read_html(f)
for x in t: print(x.shape); 
x=[x for x in t if x.shape[0]>=28][0]; print(x.columns.tolist()); print(x.head(3).to_string())
EOF`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-5000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
