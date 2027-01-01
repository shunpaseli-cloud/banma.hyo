"use strict";
(async () => {
    const r7 = await shell({ command: `for i in $(seq 1 70); do grep -q '^done' ${O}/run_partial_adoption.log && break; sleep 10; done; tail -30 ${O}/run_partial_adoption.log; tail -2 ${O}/run_partial_adoption_hist2019.log`, block_until_ms: 770000 });
    console.log(r7.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
