"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const u = await checkSubscriptionUsage({});
    const r = await shell({ command: `cd ${O} && cat protected_before.sha256 | head -5 && sha256sum -c protected_before.sha256 2>&1 | tail -4; ls report_v3.md 2>&1; cat v3/ablation_part1.csv | head -3` });
    console.log(JSON.stringify(u).match(/\d+(\.\d+)?% used/)?.[0], r.stdout, r.stderr);
})().catch(e => { console.error("CELLERR", e && e.message); });
