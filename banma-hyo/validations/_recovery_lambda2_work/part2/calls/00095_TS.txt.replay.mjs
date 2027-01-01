"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace/banma_rain_review_20261206/scripts; cat engine_base.py; echo =====; sed -n 1,95p engine_rr.py; cat ../outputs/run_configs.json 2>/dev/null | head -c 1500` });
    console.log(r.stdout.slice(0, 22000));
})().catch(e => { console.error("CELLERR", e && e.message); });
