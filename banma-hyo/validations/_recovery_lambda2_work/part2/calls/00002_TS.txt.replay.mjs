"use strict";
(async () => {
    const r2 = await shell({ command: `cd /home/workdir/banma-hyo && find / -name 'learned_model*.json' -not -path '*/proc/*' 2>/dev/null | head -30; echo ----; D=validations/adjusted_time_salvage_20261228; cat $D/build_time_features.py; echo =====; cat $D/engine.py; echo =====; cat $D/run_salvage.py; echo ====; head -c 1500 $D/adjustment_coefs_monthly.json; echo; head -3 $D/time_features.csv; head -3 $D/baseline_race_outcomes.csv; head -c 600 $D/protected_before.json` });
    console.log(r2.stdout, r2.stderr);
})().catch(e => { console.error("CELLERR", e && e.message); });
