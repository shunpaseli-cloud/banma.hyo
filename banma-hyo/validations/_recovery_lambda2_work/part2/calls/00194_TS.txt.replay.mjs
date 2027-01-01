"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `ls /workspace/anauma/chaos_lambda/ | head -30; grep -rln "est_moist\\|\\"m\\"" /workspace/anauma/chaos_lambda/*.py /workspace/anauma/chaos_lambda/*.mjs /workspace/anauma/chaos_lambda/*.js 2>/dev/null | head; cat /workspace/anauma/chaos_lambda/README* 2>/dev/null | head -60`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-5000));
})().catch(e => { console.error("CELLERR", e && e.message); });
