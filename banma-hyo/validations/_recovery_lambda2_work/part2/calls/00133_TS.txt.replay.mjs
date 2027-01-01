"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${O}; ls -la E_* frozen* 2>/dev/null; ps aux | grep E_select | grep -v grep | wc -l; for i in $(seq 1 70); do grep -q "JST\\|Error\\|Traceback\\|既に" E_select_freeze.log && break; sleep 10; done; tail -60 E_select_freeze.log`, block_until_ms: 780000 });
    console.log(r.stdout.slice(-6000));
})().catch(e => { console.error("CELLERR", e && e.message); });
