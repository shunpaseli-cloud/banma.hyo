"use strict";
(async () => {
    const r2 = await shell({ command: `cd /home/workdir/banma-hyo/data_dig_lambda2 && ls; f=$(find . -name 'README_v4*' | head -1); echo $f; grep -n -i -B2 -A14 "d_status\\|f_breeder\\|g_jockey_runner_all\\|point\\|同日\\|174" $f | head -150` });
    console.log(r2.stdout.slice(0, 14000));
})().catch(e => { console.error("CELLERR", e && e.message); });
