"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/feature29_importance_20261227; sed -n 80,239p build_features29.py` });
    console.log(r.stdout.slice(0, 16000));
})().catch(e => { console.error("CELLERR", e && e.message); });
