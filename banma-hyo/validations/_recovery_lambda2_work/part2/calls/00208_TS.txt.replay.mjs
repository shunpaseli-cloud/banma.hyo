"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const V = "/home/workdir/banma-hyo/validations";
    const r = await shell({ command: `cd ${V}; grep -n "補正持ち時計" -m5 adjusted_time_salvage_20270101_lambda2/report.md age4plus_flat_fix_20270101/report.md | cut -c1-400; ls adjusted_time_salvage_20270101_lambda2 age4plus_flat_fix_20270101 | head -60; tail -3 ${"/home/workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2"}/log_B.txt`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-7000));
})().catch(e => { console.error("CELLERR", e && e.message); });
