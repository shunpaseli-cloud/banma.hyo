"use strict";
(async () => {
    const { shell, grep, glob } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const u = await checkSubscriptionUsage({});
    console.log(JSON.stringify(u).match(/\d+(\.\d+)?% used/)?.[0]);
    const s = await shell({ command: `mkdir -p ${O} && cd /home/workdir/banma-hyo && find . -name learned_model.json -o -name learned_model_y_signals_p9.json -o -name learned_model_rain.json | sort | xargs sha256sum > ${O}/protected_before.sha256; wc -l < ${O}/protected_before.sha256; cut -c1-8 ${O}/protected_before.sha256|sort -u|tr '\\n' ' '` });
    console.log(s.stdout);
    const g = await grep({ pattern: "H_prev_all3", path: "/home/workdir/banma-hyo", glob: "*.{py,md,json}", limit: 60 });
    const files = [...new Set(g.lines.map(l => l.file))];
    console.log(files.length, files.slice(0, 60).join("\n"));
})().catch(e => { console.error("CELLERR", e && e.message); });
