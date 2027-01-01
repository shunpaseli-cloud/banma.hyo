"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `ls /home/workdir/banma-hyo/validations/v3_weight_sweep_20261213 2>&1 | head; grep -rn "A1 *=\\|YH_K *=" --include=sweeplib.py / 2>/dev/null | head -5` });
    console.log(r.stdout.slice(0, 4000));
})().catch(e => { console.error("CELLERR", e && e.message); });
