"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations; python3 -c "
import numpy as np
for p in ['retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz','feature29_importance_20261227/_wf_models.npz']:
    z=np.load(p,allow_pickle=True); print(p,{k:z[k].shape for k in z.files})
"; grep -n "np.savez\\|design\\[" retrain_prevweight_jockey_20261228/retrain_and_rank.py | head; grep -n "MODEL.graded5_age4\\|graded5_age4" -r jockey_penalty_prod_20261227/repo/frontend/src/data/learned_model.json | head -2; python3 -c "
import json;m=json.load(open('jockey_penalty_prod_20261227/repo/frontend/src/data/learned_model.json'));g=m['graded5_age4'];print({k:(v if k!='coefficients' else v) for k,v in g.items() if k not in ('training',)})" | cut -c1-1500; sed -n 100,130p jockey_penalty_prod_20261227/repo/frontend/src/age4ClassUpWet.js` });
    console.log(r.stdout.slice(0, 7000), r.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
