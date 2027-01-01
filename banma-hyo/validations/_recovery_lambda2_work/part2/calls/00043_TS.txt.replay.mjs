"use strict";
(async () => {
    const r4 = await shell({ command: `cd /home/workdir/banma-hyo && python3 -c "
import json
p=json.load(open('results_20261228_21/repo/frontend/src/data/prediction_snapshot.json'))
r=p['races'][-1]; print(list(r.keys())); print(json.dumps(r.get('selection_meta'),ensure_ascii=False)[:600]); 
for k in r:
  if k not in ('selection_comment','selection_meta'): print(k, json.dumps(r[k],ensure_ascii=False)[:300])
print(len(p['races']), p['races'][0]['race_date'], p['races'][-1]['race_date'])
"; ls shadow_records/_dryrun/add4_heavy_graded shadow_records/_dryrun/live_test_20270101 | head -20` });
    console.log(r4.stdout, r4.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
