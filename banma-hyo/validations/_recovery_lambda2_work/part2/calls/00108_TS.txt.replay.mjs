"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `grep -n "A1\\|YH_K\\|BASE0" /home/workdir/banma-hyo/validations/v3_weight_sweep_20261213/scripts/sweeplib.py | head -20` });
    console.log(r.stdout.slice(0, 4000));
})().catch(e => { console.error("CELLERR", e && e.message); });
