"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/repo/frontend/src && sed -n 1,170p gradedScoreAge4.js | cut -c1-220; python3 -c "
import json;m=json.load(open('data/learned_model_age4_elo_h50.json'));g=m.get('graded5_age4');print(json.dumps(g,ensure_ascii=False)[:1500])"`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-12000));
})().catch(e => { console.error("CELLERR", e && e.message); });
