"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace/banma-moisture-v2-runtime/frontend; ls analysis/moisture_v2/ | head -30; python3 -c "
import json;W=json.load(open('analysis/moisture_v2/training_weather_daily.json'));print(type(W), list(W)[:5] if isinstance(W,dict) else len(W))
d=W.get('days',W) if isinstance(W,dict) else W
k=sorted(d) if isinstance(d,dict) else None; print(k[:2],k[-2:],len(k)); print(d[k[0]])
print({kk:(str(v)[:200]) for kk,v in W.items() if kk!='days'} if isinstance(W,dict) else '')
"; find /workspace /home/workdir/banma-hyo -maxdepth 4 \\( -iname "*jma*" -o -iname "*etrn*" -o -iname "*amedas*" \\) 2>/dev/null | grep -v node_modules | head -30`, block_until_ms: 120000 });
    console.log(r.stdout.slice(-5000), r.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
