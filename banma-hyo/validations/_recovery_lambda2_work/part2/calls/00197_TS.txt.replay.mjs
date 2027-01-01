"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const B = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${B}; sed -n 1,60p common_ef.py | cut -c1-260; wc -l common_ef.py E_select_freeze.py evaluate_once_ef.py; ls ${O}/raw_etrn | wc -l` });
    console.log(r.stdout.slice(-9000));
})().catch(e => { console.error("CELLERR", e && e.message); });
