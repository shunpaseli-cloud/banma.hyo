"use strict";
(async () => {
    const r8 = await shell({ command: `cd /home/workdir/banma-hyo/shadow_records/prod_backfill_20261228_30 && head -3 horse_scores.csv; head -3 race_top3.csv; ls days | head; sed -n 1,30p README.md` });
    console.log(r8.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
