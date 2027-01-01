"use strict";
(async () => {
    const { read, writeFile } = globalThis.__stub;
    const src = (await read({ path: "/home/workdir/banma-hyo/validations/adjusted_time_salvage_20270101_lambda2/build_time_features_hist2019.py", limit: 500 })).content;
    let t = src.replace("OUT=f'{V}/adjusted_time_salvage_20270101_lambda2'", "import os\nOUT=os.path.dirname(os.path.abspath(__file__))");
    const cut = t.indexOf("BH=pd.read_csv(");
    t = t.slice(0, cut) + `z[['rid','date','layer','umaban','horse_key','src','w3','best3','pmargin','n_prev_timed']].to_pickle(f'{OUT}/s4_time_raw_all.pkl')
print('rows',len(z),'w3あり', z.groupby('src').w3.apply(lambda s: round(s.notna().mean(),3)).to_dict())
`;
    t = t.replace('"""補正持ち時計', '"""段階4の準備: adjusted_time_salvage_20270101_lambda2/build_time_features_hist2019.py の写し（読むだけで使用）。違いは出力だけ:\n2019〜2022年の行も含めて、馬ごとの近3走の補正持ち時計（w3・best3・pmargin）を s4_time_raw_all.pkl に保存する（元は2023年以降の行だけ保存）。\n補正持ち時計');
    t = t.replace("json.dump(log,open(f'{OUT}/adjustment_coefs_monthly_hist2019.json','w'),ensure_ascii=False,indent=1)", "json.dump(log,open(f'{OUT}/s4_adjustment_coefs_monthly.json','w'),ensure_ascii=False,indent=1)");
    await writeFile({ path: O + "/s4a_time_features.py", contents: t });
    console.log(t.length);
})().catch(e => { console.error("CELLERR", e && e.message); });
