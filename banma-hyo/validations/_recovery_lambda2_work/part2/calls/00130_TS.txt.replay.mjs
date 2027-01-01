"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/history2019_ability_test_20270101; sed -n 1,100p build_features.py` });
    console.log(r.stdout.slice(0, 9000));
})().catch(e => { console.error("CELLERR", e && e.message); });
