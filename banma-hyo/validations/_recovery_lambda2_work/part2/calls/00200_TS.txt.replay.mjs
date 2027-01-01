"use strict";
(async () => {
    const { shell, read, writeFile } = globalThis.__stub;
    const f = (await read({ path: O + "/s2_moisture.py", limit: 3000 })).content;
    await writeFile({ path: O + "/s2_moisture.py", contents: f.replace("M['prev_race']=M.official.shift(1)   #", "M['prev_race']=M.official.shift(1).ffill()   #") });
    const r = await shell({ command: `sleep 240; cd ${O}; ls raw_etrn | wc -l; tail -1 fetch_log.csv | cut -c1-50; awk -F, '$3!=200' fetch_log.csv | head`, block_until_ms: 300000 });
    console.log(r.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
