"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot; ls; sed -n 1,60p README_shadow.md; grep -n "H2" report.md 2>/dev/null | head -20; python3 - <<'EOF'
import zipfile,io,pandas as pd,collections
c=collections.Counter(); names=collections.Counter()
for ym in ['2019_01','2021_03','2022_03']:
    import glob
    fs=glob.glob(f'/home/workdir/banma-hyo/data_dig_lambda2/raw/monthly/races_{ym}.zip')+glob.glob(f'/workspace/banma_confidence_backtest_2023_2026/cache/races_{ym}.download')
    z=zipfile.ZipFile(fs[0])
    n=[x for x in z.namelist() if 'racelist' in x][0]
    d=pd.read_csv(io.BytesIO(z.read(n)),encoding='utf-8-sig')
    d=d[d['競馬場'].str.startswith('帯広')]
    c.update(d['競走種類名称']); 
    print(d[d['競走種類名称']!='普通'][['競走年月日','レース名','競走種類名称','条件']].head(5).to_string())
print(c)
EOF
ls /workspace/banma_confidence_backtest_2023_2026/cache | head -3; ls /workspace/banma_confidence_backtest_2023_2026/cache | wc -l` });
    console.log(r.stdout.slice(0, 9000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
