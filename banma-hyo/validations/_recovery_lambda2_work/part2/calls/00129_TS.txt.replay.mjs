"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/history2019_ability_test_20270101; ls; grep -n "h19_" *.py | head -20` });
    console.log(r.stdout.slice(0, 6000));
})().catch(e => { console.error("CELLERR", e && e.message); });
