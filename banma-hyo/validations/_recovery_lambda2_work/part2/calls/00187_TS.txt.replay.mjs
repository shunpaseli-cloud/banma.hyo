"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const D = "/home/workdir/banma-hyo/data_dig_lambda2";
    const r = await shell({ command: `cd ${D}/outputs; for f in w0_jma_10min_obihiro_parsed_v3.csv w1_race_weather_prerace_jma10min_v3.csv w2_jma_daily_obs_summary_v3.csv /workspace/anauma/weather/jma_obihiro_daily.csv; do echo "== $f"; head -3 $f | cut -c1-400; wc -l < $f; tail -1 $f | cut -c1-120; done; ls ${D}/raw/jma_10min | head -3; ls ${D}/raw/jma_10min | wc -l; ls ${D}/raw/jma_10min | tail -2; ls ${D}/raw | head; ls ${D}/*.md ${D}/outputs/*.md 2>/dev/null | head`, block_until_ms: 120000 });
    console.log(r.stdout.slice(-6000));
})().catch(e => { console.error("CELLERR", e && e.message); });
