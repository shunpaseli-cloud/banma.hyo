"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/data_dig_lambda2; ls; head -c 1500 outputs/monthly_sources_v2.json; echo; ls -d /workspace/* | head -80; find / -iname "*RaceData*" -o -iname "*monthly*zip*" 2>/dev/null | grep -v proc | head -20` });
    console.log(r.stdout.slice(0, 9000));
})().catch(e => { console.error("CELLERR", e && e.message); });
