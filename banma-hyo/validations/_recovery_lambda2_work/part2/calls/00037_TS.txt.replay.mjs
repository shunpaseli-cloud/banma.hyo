"use strict";
(async () => {
    const { read } = globalThis.__stub;
    const sh = await shell({ command: `cd /home/workdir/banma-hyo && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > ${O}/protected_after.sha256; comm -23 ${O}/protected_before.sha256 ${O}/protected_after.sha256 | wc -l; wc -l < ${O}/protected_after.sha256; awk '{print $1}' ${O}/protected_after.sha256 | sort -u | wc -l; date '+%-m月%-d日 %H:%M'` });
    const u3 = await checkSubscriptionUsage({});
    console.log(sh.stdout, String(u3).split("\n")[1]);
})().catch(e => { console.error("CELLERR", e && e.message); });
