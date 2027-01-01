"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `sleep 150; cd ${O}; ls raw_etrn | wc -l; ps aux|grep s1_fetch|grep -v grep|wc -l; python3 s2_moisture.py 2>&1 | tail -60`, block_until_ms: 700000 });
    console.log(r.stdout.slice(-12000), r.stderr.slice(-2000));
})().catch(e => { console.error("CELLERR", e && e.message); });
