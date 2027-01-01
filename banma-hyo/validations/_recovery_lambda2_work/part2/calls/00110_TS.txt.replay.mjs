"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /tmp && python3 -c "
import pickle,numpy as np
b=pickle.load(open('/workspace/banma_seasonal_why_20261214/outputs/o_boxes.pkl','rb'))
d=b['PROD']['score']-b['PROD']['base']; d=d[np.isfinite(d)]
u,c=np.unique(np.round(d,4),return_counts=True); print(list(zip(u,c))[:20], len(d))
"` });
    console.log(r.stdout, r.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
