"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const B = "/home/workdir/banma-hyo";
    const r = await shell({ command: `cd ${B}/validations; wc -l one_hit_vs_zero_hit_20261228/dump_baseline.py; cat one_hit_vs_zero_hit_20261228/dump_baseline.py | head -150` });
    console.log(r.stdout.slice(0, 12000));
})().catch(e => { console.error("CELLERR", e && e.message); });
