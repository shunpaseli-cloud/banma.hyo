"use strict";
(async () => {
    const { shell, read, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    let s = (await read({ path: O + "/v3_ablation_part1.py", limit: 1000 })).content;
    const start = s.indexOf("def yscore(rc,X):");
    const end = s.indexOf("yrun('既存の係数×既存の特徴（再現の確認）',None)");
    const vec = `# ベクトル化（v1 は1変種4分で遅すぎたため）: 行ごとのモデル係数を前もって並べる
ROWS=[];RACE=[];POS=[]
for k,rc in enumerate(Ym):
    for h,u in enumerate(rc['u']): ROWS.append(KI[(rc['rid'],int(u))]); RACE.append(k); POS.append(h)
ROWS=np.array(ROWS); RACE=np.array(RACE)
mids=MOR[ROWS]; HI=P2['kind'][mids]=='hi'
MU=P2['mu'][mids].astype(float); SDm=np.maximum(np.nan_to_num(P2['sd'][mids].astype(float),nan=1.0),1e-9); Bm=P2['b'][mids].astype(float)
MU=np.nan_to_num(MU); Bm=np.nan_to_num(Bm)
HS=XD[ROWS,24]
MINE=np.array([[F[c].values[key_f[(Ym[k]['rid'],int(Ym[k]['u'][h]))]] if (Ym[k]['rid'],int(Ym[k]['u'][h])) in key_f else np.nan for c in C36] for k,h in zip(RACE,POS)],float)
def raw_of(X):
    XX=np.hstack([X,np.where(HI[:,None],X,np.nan)])
    Z=(np.where(np.isnan(XX),MU,XX)-MU)/SDm; Z[:,36:]=np.where(HI[:,None],Z[:,36:],0.0)
    return Bm[:,0]+(Bm[:,1:73]*Z).sum(1)
def yrun(name,swap):
    X=XH[ROWS].copy()
    if isinstance(swap,str) and swap=='all': X=MINE.copy()
    elif swap:
        for c in swap: j=C36.index(c); X[:,j]=MINE[:,j]
    raw=raw_of(X); same=0
    for k,rc in enumerate(Ym):
        t=RACE==k; r=raw[t]; pen=np.where(rc['mem'],0.0,0.05*np.minimum(np.nan_to_num(HS[t]),3.0)); s0=np.maximum(r,0.001)-pen
        s=s0-np.where(rc['lowj'],0.05*float(np.std(s0)),0.0); same+=int(box3(rc,s)==BR.loc[rc['rid'],'box'])
    rows.append(dict(layer='≤3歳',variant=name,races=len(Ym),box_same=same,box_same_rate=round(same/len(Ym)*100,1))); print(rows[-1],flush=True)
    pd.DataFrame(rows).to_csv(f'{W}/ablation_part1_progress.csv',index=False,encoding='utf-8-sig')
def yscore(rc,X): return None
`;
    s = s.slice(0, start) + vec + s.slice(end);
    s = s.replace("myrun(Ym,'既存の係数×既存の特徴（順位相関の確認）',lambda rc: yscore(rc,XH[[KI[(rc['rid'],int(u))] for u in rc['u']]]))\n", "");
    s = s.replace('"""作業2-1:', '"""作業2-1（v2: ≤3歳の計算をベクトル化。v1は遅くて途中で止めた）:');
    await writeFile({ path: O + "/v3_ablation_part1_v2.py", contents: s });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 nohup python3 v3_ablation_part1_v2.py > v3/ablation_part1_v2.log 2>&1 & sleep 420; tail -20 ${O}/v3/ablation_part1_v2.log`, block_until_ms: 500000 });
    console.log(r.stdout.slice(-5000));
})().catch(e => { console.error("CELLERR", e && e.message); });
