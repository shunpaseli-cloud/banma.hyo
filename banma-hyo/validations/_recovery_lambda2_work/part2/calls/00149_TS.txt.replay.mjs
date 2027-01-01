"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/repo/frontend/src; wc -l gradedScoreAge4.js; sed -n 1,200p gradedScoreAge4.js | cut -c1-220; grep -n "class_up\\|wet\\|classUp" boxSelection.js age4*.js 2>/dev/null | head -20; ls | head -60` });
    console.log(r.stdout.slice(0, 14000));
})().catch(e => { console.error("CELLERR", e && e.message); });
