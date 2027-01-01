"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd ${"/home/workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2"}; for i in $(seq 1 60); do grep -q ALLDONE log_D.txt 2>/dev/null && break; grep -qi "error\\|Traceback" log_*.txt run_s3.out && break; sleep 10; done; date; cat run_s3.out; tail -4 log_C.txt; head -30 log_D.txt`, block_until_ms: 700000 });
    console.log(r.stdout.slice(-8000), r.stderr);
})().catch(e => { console.error("CELLERR", e && e.message); });
