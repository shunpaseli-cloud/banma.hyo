"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `grep -n "ctype\\|cval\\|def parse_class\\|def klass\\|re\\.\\(search\\|match\\)" -B1 -A8 /workspace/banma_card_horse_score_experiment/pipeline.py | head -70; python3 -c "
import json;u=json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json'));L=u if isinstance(u,list) else u.get('races',u);
L=list(L.values()) if isinstance(L,dict) else L
x=[r for r in L if '2022-12' in str(r.get('date',r.get('d','')))][:3]
for r in x: print({k:r[k] for k in r if k not in ('horses','runners','h')})
"`, block_until_ms: 120000 });
    console.log(r.stdout.slice(-6000), r.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
