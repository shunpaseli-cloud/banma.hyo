"use strict";
(async () => {
    const r8 = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd
R=pd.read_csv('results_all_slices.csv')
pd.set_option('display.width',250)
for kind in ['通算(2023前半除く)','層','水分帯_公式','水分帯_発走前','半期','層×発走前水分帯']:
    x=R[(R.kind==kind)&(R['mode']=='前向き')&R.candidate.isin(['基準','A','B','C','A_cell','B_cell','C_cell','C_stable'])]
    print('##',kind); print(x.pivot_table(index='slice',columns='candidate',values=['hits'],aggfunc='first').to_string())
    print(x.pivot_table(index='slice',columns='candidate',values=['roi'],aggfunc='first').to_string())
    print(x.pivot_table(index='slice',columns='candidate',values=['zero'],aggfunc='first').to_string())
"
python3 -c "
import pandas as pd
F=pd.read_csv('${O}/forward_selection_log.csv')
for _,r in F[F.candidate.isin(['A','B','C','C_stable'])].iterrows(): print(r.half,r.candidate,r.selection[:230])
"` });
    console.log(r8.stdout, r8.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
