"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations && sed -n 1,46p feature29_importance_20261227/baseline_check.py | cut -c1-250; python3 -c "
import sys;sys.path.insert(0,'feature29_importance_20261227');import baseline_check as BC,collections
R=BC.load_races();c=collections.Counter((r['layer'],r['method'],r.get('source')) for r in R);print(c)"`, block_until_ms: 120000 });
    console.log(r.stdout.slice(-5000), r.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
