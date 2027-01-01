"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/pedigree_20270101_lambda2";
    const [u, r] = await Promise.all([checkSubscriptionUsage({}), shell({ command: `cd /home/workdir/banma-hyo && mkdir -p ${O} && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > ${O}/protected_before.sha256; wc -l < ${O}/protected_before.sha256; awk '{print $1}' ${O}/protected_before.sha256 | sort -u | wc -l; S=/home/workdir/banma-v2-rebuild/share_for_lambda; ls $S | head -30; head -3 $S/pedigree.csv; wc -l $S/pedigree.csv; tail -40 $S/README* | head -60; B=data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv; head -2 $B; wc -l $B` })]);
    console.log(String(u).split("\n")[1]);
    console.log(r.stdout, r.stderr.slice(-300));
})().catch(e => { console.error("CELLERR", e && e.message); });
