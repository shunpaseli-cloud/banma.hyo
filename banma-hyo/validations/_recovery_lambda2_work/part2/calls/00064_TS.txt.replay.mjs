"use strict";
(async () => {
    const r7 = await shell({ command: `for i in $(seq 1 75); do grep -q '^done' ${O}/run_pedigree_eval.log && break; grep -q Traceback ${O}/run_pedigree_eval.log && break; sleep 10; done; tail -50 ${O}/run_pedigree_eval.log`, block_until_ms: 780000 });
    console.log(r7.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
