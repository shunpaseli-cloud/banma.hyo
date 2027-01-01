"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/data_dig_lambda2/outputs; ls | head -80; for f in *_v4.csv; do echo "$f: $(head -1 $f | cut -c1-300)"; done 2>/dev/null | head -30; grep -rl "補正持ち時計\\|補正タイム\\|corrected_time\\|adj_time" /home/workdir/banma-hyo/validations/*/report*.md 2>/dev/null | head`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-8000));
})().catch(e => { console.error("CELLERR", e && e.message); });
