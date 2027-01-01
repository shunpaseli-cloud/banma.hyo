"use strict";
(async () => {
    const r2 = await shell({ command: `cd /home/workdir/banma-hyo/results_20261228_21/repo/frontend/src/data && ls racecards | tail -5; f=$(ls racecards/* | tail -1); echo $f; head -c 1500 $f; echo; echo ---; head -c 800 band_prevday.json; echo; echo ---; head -c 800 prediction_snapshot.json; echo; ls /home/workdir/banma-hyo/shadow_records | head; ls past | tail -3` });
    console.log(r2.stdout, r2.stderr.slice(-300));
})().catch(e => { console.error("CELLERR", e && e.message); });
