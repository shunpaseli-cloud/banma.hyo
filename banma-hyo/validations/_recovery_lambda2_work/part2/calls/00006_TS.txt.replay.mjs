"use strict";
(async () => {
    const r4 = await shell({ command: `cd /home/workdir/banma-hyo && O=validations/adjusted_time_salvage_20270101_lambda2 && mkdir -p $O && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > $O/protected_before.sha256; wc -l $O/protected_before.sha256; awk '{print $1}' $O/protected_before.sha256 | sort | uniq -c; grep -n -i "prerace\\|前日\\|official" validations/missed_horse_profile_20270101/report.md | head -20; grep -n -i "prerace\\|pred_moist\\|moist" validations/missed_horse_profile_20270101/swap_sim.py | head -20; sed -n 1,80p validations/feature29_importance_20261227/baseline_check.py` });
    console.log(r4.stdout, r4.stderr);
})().catch(e => { console.error("CELLERR", e && e.message); });
