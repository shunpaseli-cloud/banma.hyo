"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/young_sire_4th_20270101_lambda2";
    const [u, r] = await Promise.all([checkSubscriptionUsage({}), shell({ command: `cd /home/workdir/banma-hyo && mkdir -p ${O} && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > ${O}/protected_before.sha256; wc -l < ${O}/protected_before.sha256; awk '{print $1}' ${O}/protected_before.sha256 | sort -u | wc -l; python3 -c "
import pandas as pd
T=pd.read_pickle('validations/pedigree_20270101_lambda2/_pedigree_features_v2.pkl')
print(T.columns.tolist()[:40])
T['y']=T.rid.str[:4]
print(T[T.own_n<=2].groupby('y').size().to_dict())
"` })]);
    console.log(String(u).split("\n")[1]);
    console.log(r.stdout, r.stderr.slice(-300));
})().catch(e => { console.error("CELLERR", e && e.message); });
