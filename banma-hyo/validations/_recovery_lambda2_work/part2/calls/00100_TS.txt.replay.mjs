"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/data_dig_lambda2/raw; ls; ls monthly | head -3; ls monthly | wc -l; unzip -l monthly/races_2019_01.zip; python3 - <<'EOF'
import zipfile
z=zipfile.ZipFile('/home/workdir/banma-hyo/data_dig_lambda2/raw/monthly/races_2019_01.zip')
for n in z.namelist():
    b=z.read(n)
    for enc in ('cp932','utf-8'):
        try: t=b.decode(enc); break
        except: pass
    print(n, len(b)); print(t[:800])
EOF
grep -il "payout\\|払戻\\|三連単" ../README*.md ../scripts/* 2>/dev/null | head` });
    console.log(r.stdout.slice(0, 6000), r.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
