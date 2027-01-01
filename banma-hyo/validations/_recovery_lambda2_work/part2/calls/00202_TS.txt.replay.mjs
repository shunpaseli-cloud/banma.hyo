"use strict";
(async () => {
    const { shell, read, writeFile } = globalThis.__stub;
    let f = (await read({ path: O + "/s2_moisture.py", limit: 3000 })).content;
    f = f.replace("T=num(r[6]) if str(r[6]).strip()!='--' else np.nan", "Tm=num(r[6]) if str(r[6]).strip()!='--' else np.nan").replace("Tx,Tn,T,RH,U,SUN=row.Tmax,row.Tmin,row.T,row.RH,row.U,row.SUN", "Tx,Tn,T,RH,U,SUN=row.Tmax,row.Tmin,row.Tm,row.RH,row.U,row.SUN");
    await writeFile({ path: O + "/s2_moisture.py", contents: f });
    const r = await shell({ command: `cd ${O}; python3 s2_moisture.py 2>&1 | tail -70`, block_until_ms: 700000 });
    console.log(r.stdout.slice(-12000), r.stderr.slice(-2000));
})().catch(e => { console.error("CELLERR", e && e.message); });
