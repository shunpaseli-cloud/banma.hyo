"use strict";
(async () => {
    const r3 = await shell({ command: `cd /home/workdir/banma-hyo && find . -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' | grep -v node_modules | head -40 | tee /tmp/l2_prot_list.txt | wc -l; python3 -c "
import json;d=json.load(open('validations/adjusted_time_salvage_20261228/protected_before.json'));print(len(d));[print(k,v['sha256'][:12]) for k,v in list(d.items())[:12]]"; grep -n "def \\|^import\\|^from\\|OUT\\|to_csv\\|open(" validations/feature29_importance_20261227/baseline_check.py | head -40; ls validations/missed_horse_profile_20270101/; head -c 2500 validations/missed_horse_profile_20270101/report.md` });
    console.log(r3.stdout, r3.stderr);
})().catch(e => { console.error("CELLERR", e && e.message); });
