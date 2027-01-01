"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${O} && sed -e "s/B_feat.pkl/B_feat_v2.pkl/g; s/B_race.pkl/B_race_v2.pkl/g; s/bm={b:st.sled.values\\[band==b\\].mean() for b in set(band)}/bm={b:np.nanmean(st.sled.values[band==b]) for b in set(band)}/; s/x\\['w_rel'\\]=sl-same.mean()/x['w_rel']=sl-np.nanmean(same)/" stageB_features.py > stageB_features_v2.py && python3 - <<'EOF'
p='stageB_features_v2.py'; s=open(p).read()
s=s.replace("H=H.merge(ST,on=['rid','umaban'],how='left')","H=H.merge(ST,on=['rid','umaban'],how='left')\nBS=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','umaban','pre_sled_kg'])\nH=H.merge(BS,on=['rid','umaban'],how='left'); H['sled']=H.pre_sled_kg.fillna(H.sled)  # v2: 月次ZIPの負担重量の読み違い(2023年以降で最大15%欠損)を b の pre_sled_kg で補う",1)
s=s.replace('"""段階B:','"""段階B v2（v1のそり重量の欠損と帯平均のNaNを直した版。v1出力は残す）:',1)
open(p,'w').write(s)
EOF
grep -n "nanmean\\|pre_sled_kg\\|_v2.pkl" stageB_features_v2.py | head; sed -e "s/B_feat.pkl/B_feat_v2.pkl/g; s/B_race.pkl/B_race_v2.pkl/g; s/C_y_raw.npz/C_y_raw_v3.npz/g; s/C_o_score_v2.npz/C_o_score_v3.npz/g; s/C_o_info_v2.json/C_o_info_v3.json/g; s/C_horse_scores_v2.pkl/C_horse_scores_v3.pkl/g; s/^# v2: .*/# v3: 特徴量を B v2（そり重量修正）に替えた版。O層の欠損0埋めは v2 と同じ。/" stageC_scores_v2.py > stageC_scores_v3.py && grep -c "_v3\\|_v2.pkl" stageC_scores_v3.py && PYTHONDONTWRITEBYTECODE=1 python3 stageB_features_v2.py 2>&1 | tail -3 && PYTHONDONTWRITEBYTECODE=1 python3 stageC_scores_v3.py 2>&1 | tail -4 && python3 -c "
import pandas as pd
F=pd.read_pickle('B_feat_v2.pkl'); print(F[['sled_weight','w_rel','body_weight']].isna().mean().round(4).to_dict())"`, block_until_ms: 780000 });
    console.log(r.stdout.slice(-3000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
