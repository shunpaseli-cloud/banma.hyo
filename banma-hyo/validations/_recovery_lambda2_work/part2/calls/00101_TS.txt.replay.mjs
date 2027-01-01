"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/data_dig_lambda2/raw; ls monthly | sed -n '1p;$p'; ls banei_db | head; ls v4 | head; sed -n 1,60p ../README_v2.md` });
    console.log(r.stdout.slice(0, 8000));
})().catch(e => { console.error("CELLERR", e && e.message); });
