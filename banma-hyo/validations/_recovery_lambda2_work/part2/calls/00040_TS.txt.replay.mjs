"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/rain_slow_4box_fixed_20270101_lambda2";
    const [u, r] = await Promise.all([checkSubscriptionUsage({}), shell({ command: `cd /home/workdir/banma-hyo && mkdir -p ${O} && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > ${O}/protected_before.sha256; wc -l < ${O}/protected_before.sha256; awk '{print $1}' ${O}/protected_before.sha256 | sort -u; ls; ls results_20261228_21/repo 2>/dev/null | head; ls results_20261228_21/repo/frontend/src/data | head -40` })]);
    console.log(String(u).split("\n")[1]);
    console.log(r.stdout, r.stderr.slice(-300));
})().catch(e => { console.error("CELLERR", e && e.message); });
