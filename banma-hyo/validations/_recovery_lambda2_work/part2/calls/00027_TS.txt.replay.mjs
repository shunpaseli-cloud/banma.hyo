"use strict";
(async () => {
    const sh = await shell({ command: `cd /home/workdir/banma-hyo && O=validations/adjusted_time_salvage_20270101_lambda2 && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > $O/protected_after.sha256; diff $O/protected_before.sha256 $O/protected_after.sha256 && echo SAME; wc -l < $O/protected_after.sha256; ls validations/adjusted_time_salvage_20261228/ | wc -l; ls -la validations/adjusted_time_salvage_20261228/__pycache__ | tail -3; date '+%-m月%-d日 %H:%M'` });
    const u3 = await checkSubscriptionUsage({});
    console.log(sh.stdout, String(u3).split("\n")[1]);
})().catch(e => { console.error("CELLERR", e && e.message); });
