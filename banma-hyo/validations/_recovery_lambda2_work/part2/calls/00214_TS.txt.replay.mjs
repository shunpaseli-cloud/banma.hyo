"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd ${"/home/workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2"}; PYTHONDONTWRITEBYTECODE=1 python3 s4a_time_features.py > log_s4a.txt 2>&1; tail -3 log_s4a.txt; date; cat log_B.txt | tail -3; ls *.pkl`, block_until_ms: 700000 });
    console.log(r.stdout, r.stderr);
})().catch(e => { console.error("CELLERR", e && e.message); });
