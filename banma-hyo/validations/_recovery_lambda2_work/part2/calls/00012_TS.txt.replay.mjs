"use strict";
(async () => {
    const r8 = await shell({ command: `sleep 420; cat ${O}/run_partial_adoption.log; ps aux | grep run_partial | grep -v grep | wc -l`, block_until_ms: 600000 });
    console.log(r8.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
