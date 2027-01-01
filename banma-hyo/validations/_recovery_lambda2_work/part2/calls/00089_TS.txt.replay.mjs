"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/feature29_importance_20261227; ls; wc -l baseline_check.py; sed -n 1,200p baseline_check.py; echo ----; ls /workspace/banma_age_models /workspace/banma_age_models/outputs 2>&1 | head -60` });
    console.log(r.stdout.slice(0, 20000));
})().catch(e => { console.error("CELLERR", e && e.message); });
