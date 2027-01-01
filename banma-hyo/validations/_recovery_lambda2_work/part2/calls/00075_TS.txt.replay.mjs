"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/age3_prior_bonus_frozen_20270101_lambda2";
    const D = "/home/workdir/banma-hyo/data_dig_lambda2/outputs";
    const [u, r] = await Promise.all([checkSubscriptionUsage({}), shell({ command: `cd /home/workdir/banma-hyo && mkdir -p ${O} && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > ${O}/protected_before.sha256; wc -l < ${O}/protected_before.sha256; awk '{print $1}' ${O}/protected_before.sha256 | sort -u | wc -l; ls ${D}; for f in d_status_history_v4.csv f_breeder_owner_prior_v4.csv g_jockey_runner_all_v4.csv; do echo == $f; head -2 ${D}/$f; wc -l < ${D}/$f; done; grep -n -i -A12 "d_status\\|f_breeder\\|g_jockey" ${D}/README_v4.md | head -120` })]);
    console.log(String(u).split("\n")[1]);
    console.log(r.stdout.slice(0, 12000), r.stderr.slice(-300));
})().catch(e => { console.error("CELLERR", e && e.message); });
