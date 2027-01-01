"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const u = await checkSubscriptionUsage({});
    const O = "/home/workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2";
    const B = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `mkdir -p ${O} && cd /home/workdir/banma-hyo && awk '{print $2}' ${B}/protected_before.sha256 | xargs sha256sum > ${O}/protected_before.sha256 && diff <(sort ${B}/protected_before.sha256) <(sort ${O}/protected_before.sha256) && echo SHA_SAME; wc -l ${O}/protected_before.sha256; wc -l /workspace/banma-moisture-v2-runtime/frontend/scripts/moisture_v2.py; ls /workspace/banma-moisture-v2-runtime/frontend/scripts/ | head -30; ls /workspace | grep -i "jma\\|weather\\|moist\\|rain" | head -30` });
    console.log(JSON.stringify(u).match(/\d+(\.\d+)?% used/)?.[0], r.stdout, r.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
