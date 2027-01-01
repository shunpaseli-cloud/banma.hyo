"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/feature29_importance_20261227; cat capture_walkforward_models.py; echo ======; sed -n 1,80p build_features29.py; wc -l build_features29.py` });
    console.log(r.stdout.slice(0, 18000));
})().catch(e => { console.error("CELLERR", e && e.message); });
