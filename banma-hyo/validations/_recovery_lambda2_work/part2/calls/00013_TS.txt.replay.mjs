"use strict";
(async () => {
    const r9 = await shell({ command: `sleep 780; cat ${O}/run_partial_adoption.log | tail -5; ps aux | grep run_partial | grep -v grep | wc -l`, block_until_ms: 850000 });
    console.log(r9.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
