"use strict";
(async () => {
    const r11 = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd
R=pd.read_csv('results_all_slices_hist2019.csv')
for kind in ['層','半期','層×発走前水分帯','水分帯_公式']:
    y=R[(R['mode']=='前向き')&(R.kind==kind)&R.candidate.isin(['基準','A','A_cell'])]
    print(y.pivot_table(index='slice',columns='candidate',values=['hits','roi','zero'],aggfunc='first').round(1).to_string())
y=R[(R['mode']=='事後選択')&(R.kind=='層')&R.candidate.isin(['基準','C_cell','C_stable'])]
print(y.pivot_table(index='slice',columns='candidate',values=['hits','roi','zero'],aggfunc='first').round(1).to_string())
"; python3 -c "
import pandas as pd
F=pd.read_csv('${O}/forward_selection_log_hist2019.csv')
for _,r in F[F.candidate=='A'].iterrows(): print(r.half,r.selection[:120])
"; cat ${O}/posthoc_selection.json | python3 -c "import json,sys;d=json.load(sys.stdin);[print(k,v.get('feature'),v.get('params'),v.get('mult')) for k,v in d.items()]"` });
    console.log(r11.stdout, r11.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
