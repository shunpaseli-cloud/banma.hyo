"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace/anauma/chaos_lambda; grep -n "moist\\|\\bm:\\|m =\\|estimate" dump_features.mjs | head -30`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-5000));
})().catch(e => { console.error("CELLERR", e && e.message); });
