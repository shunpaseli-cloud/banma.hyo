"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${O} && python3 -c "
import numpy as np,pandas as pd,json
s=np.load('C_o_score.npz')['score']; print(np.isfinite(s).sum())
print(json.load(open('C_o_info.json'))[:5])
S=pd.read_pickle('C_horse_scores.pkl'); print(S.groupby('layer').score.apply(lambda v: np.isfinite(v).mean()))
"` });
    console.log(r.stdout, r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
