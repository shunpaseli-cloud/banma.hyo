"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot; head -c 2500 frozen_rule.json; echo; sed -n 1,40p preregistration.md; grep -n "H2" ../history2019_ability_test_20270101/report.md | head -15; grep -n "def h2\\|H2\\|h2_" common.py | head -30` });
    console.log(r.stdout.slice(0, 12000));
})().catch(e => { console.error("CELLERR", e && e.message); });
