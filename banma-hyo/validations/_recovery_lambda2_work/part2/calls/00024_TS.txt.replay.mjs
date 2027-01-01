"use strict";
(async () => {
    const [u2, r9] = await Promise.all([checkSubscriptionUsage({}), shell({ command: `for i in $(seq 1 75); do grep -q '^done' ${O}/run_partial_adoption_hist2019.log && break; sleep 10; done; tail -3 ${O}/run_partial_adoption_hist2019.log`, block_until_ms: 770000 })]);
    console.log(String(u2).split("\n")[1]);
    console.log(r9.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
