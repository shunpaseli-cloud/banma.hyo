"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${O}; sha256sum frozen_rule_2019_2023.json > frozen_rule_2019_2023.sha256; python3 -c "
import json; r=json.load(open('frozen_rule_2019_2023.json'))
print(r['saved_at_jst']); print(json.dumps(r['baseline_selection'],ensure_ascii=False))
for k,v in r['chosen'].items():
    print(k, None if v is None else {kk:vv for kk,vv in v.items() if kk not in ('models',)})
"` });
    console.log(r.stdout.slice(-5000));
})().catch(e => { console.error("CELLERR", e && e.message); });
