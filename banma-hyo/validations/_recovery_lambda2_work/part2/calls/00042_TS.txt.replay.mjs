"use strict";
(async () => {
    const r3 = await shell({ command: `cd /home/workdir/banma-hyo/results_20261228_21/repo/frontend/src/data && python3 -c "
import json
d=json.load(open('racecards/racecard_2026-12-21.json'))
r=d['races'][0]; print([k for k in r.keys()])
e=r.get('entries') or r.get('horses'); print(json.dumps(e[0],ensure_ascii=False)[:1200])
b=json.load(open('band_prevday.json')); k=list(b['days'])[-1]; print(json.dumps(b['days'][k],ensure_ascii=False)[:900])
p=json.load(open('prediction_snapshot.json')); print(list(p.keys())); 
for k,v in p.items():
  if k!='meta': print(k, type(v), (list(v.keys())[:5] if isinstance(v,dict) else (json.dumps(v[0],ensure_ascii=False)[:900] if isinstance(v,list) and v else '')))
"; ls /home/workdir/banma-hyo/shadow_records/* | head; ls racecards | head -3; ls racecards | wc -l` });
    console.log(r3.stdout, r3.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
