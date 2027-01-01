"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const u = await checkSubscriptionUsage({});
    console.log(JSON.stringify(u).match(/\d+(\.\d+)?% used/)?.[0]);
    const r = await shell({ command: `cd /home/workdir/banma-hyo; ls ops/prod | head; grep -n "graded5\\|class_up\\|wet_class\\|YH_K\\|A1" ops/prod/prod_predict.py | head -20; grep -rln "graded5" --include=*.js --include=*.mjs --include=*.py validations/*/repo/frontend/src 2>/dev/null | head -5; python3 -c "
import pickle,numpy as np
b=pickle.load(open('/workspace/banma_seasonal_why_20261214/outputs/o_boxes.pkl','rb'))
d=b['PROD']['score']-b['PROD']['base']; f=np.isfinite(d); print('nonzero share',np.mean(np.abs(d[f])>1e-12), 'uniq wv-ish', np.unique(np.round(np.abs(d[f]),3))[:5])
"; python3 -c "
import numpy as np; a=np.load('/workspace/banma_age_models/outputs/horse_arrays.npz'); print(a.files, a['X29'].shape)"; head -2 /workspace/banma_age_models/outputs/horse_index.csv` });
    console.log(r.stdout.slice(-5000), r.stderr.slice(-1000));
})().catch(e => { console.error("CELLERR", e && e.message); });
