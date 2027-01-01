#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""パート2ハイブリッド: body_weight だけ代替値、moist_x_body / body_x_sled は prev_bw のまま（および body_x_sled も代替値）。
stage1 のスクリプトをハイブリッド追加前まで実行して名前空間を再利用する。"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(f'{HERE}/run_body_sled_bw_alt.py').read()
src = src.split("# ---------------- 集計")[0]
exec(compile(src, 'stage1', 'exec'))

HYB = {
    'P2_hyb_last3median_bodyonly': (S['bw_last3_median'], PREV, PREV, 'body_weight=過去3走中央値、moist_x_body・body_x_sled は prev_bw'),
    'P2_hyb_last3mean_bodyonly': (S['bw_last3_mean'], PREV, PREV, 'body_weight=過去3走平均、moist_x_body・body_x_sled は prev_bw'),
    'P2_hyb_ewma5_bodyonly': (S['bw_ewma5'], PREV, PREV, 'body_weight=EWMA5、moist_x_body・body_x_sled は prev_bw'),
    'P2_hyb_last3median_body_sled': (S['bw_last3_median'], PREV, S['bw_last3_median'], 'body_weight・body_x_sled=過去3走中央値、moist_x_body は prev_bw'),
    'P2_hyb_fb_agesex_bodyonly': (PREV_FB_AGESEX, PREV, PREV, 'body_weight のみ欠損時に同年齢同性別中央値で補完、他2特徴は prev_bw'),
}
for nm, (a, b, c, d) in HYB.items():
    add(nm, evaluate_design(design_races(set_bw3(a, b, c))), 'part2_hybrid', d, a)

rows = []
for nm, Ev in EV.items():
    for rr in EN.metrics_rows(nm, Ev, BASE):
        rr.update(META[nm]); rows.append(rr)
M = pd.DataFrame(rows)
M.to_csv(f'{HERE}/candidate_metrics.csv', index=False, encoding='utf-8-sig')
miss = pd.DataFrame([dict(candidate=k, **v) for k, v in META.items()])
miss.to_csv(f'{HERE}/candidate_missing_rates.csv', index=False, encoding='utf-8-sig')

RB = BASE[['rid', 'date', 'layer']].copy()
RB['modeled'] = [rc['modeled'] for rc in E.races]
cols = {}
for nm, Ev in EV.items():
    for k in ['box', 'hit', 'pay', 'zero']:
        cols[f'{k}__{nm}'] = Ev[k].values
RB = pd.concat([RB, pd.DataFrame(cols)], axis=1)
RB.to_csv(f'{HERE}/race_boxes_by_candidate.csv', index=False, encoding='utf-8-sig')

# 差分レース（基準と BOX が異なるレース）
diff = []
for nm, Ev in EV.items():
    if nm == 'BASE_H_prev_all3': continue
    ch = RB.box__BASE_H_prev_all3.values != Ev.box.values
    for i in np.where(ch)[0]:
        diff.append(dict(candidate=nm, rid=RB.rid[i], date=RB.date[i], layer=RB.layer[i], box_base=RB.box__BASE_H_prev_all3[i], box_cand=Ev.box.values[i],
                         hit_base=int(BASE.hit.values[i]), hit_cand=int(Ev.hit.values[i]), pay_base=float(BASE.pay.values[i]), pay_cand=float(Ev.pay.values[i]),
                         zero_base=int(BASE.zero.values[i]), zero_cand=int(Ev.zero.values[i])))
pd.DataFrame(diff).to_csv(f'{HERE}/race_box_diffs_vs_base.csv', index=False, encoding='utf-8-sig')

# 層チェック: ≥4歳平場・重賞が全候補で基準と同一か
chk = {}
for nm, Ev in EV.items():
    o = RB.layer.values != '≤3歳'
    chk[nm] = bool((Ev.box.values[o] == BASE.box.values[o]).all())

# 欠損フォールバックの効果: prev_bw 欠損馬を含む modeled レースに限定した比較
miss_rids = set()
for r in E.R:
    if (~np.isfinite(PREV[RIDX[r['rid']]])).any(): miss_rids.add(r['rid'])
fbrows = []
for nm in ['BASE_H_prev_all3', 'P2_prev_bw_fallback_agesex', 'P2_prev_bw_fallback_racemedian', 'P2_hyb_fb_agesex_bodyonly']:
    Ev = EV[nm]
    for pn, f in EN.PERIODS.items():
        m = Ev.rid.isin(miss_rids).values & Ev.date.map(f).values
        a = EN.agg(Ev, m)
        fbrows.append(dict(candidate=nm, subset='prev_bw欠損馬を含むmodeledレース', period=pn, **a))
FB = pd.DataFrame(fbrows)
FB.to_csv(f'{HERE}/fallback_missing_race_subset.csv', index=False, encoding='utf-8-sig')

PROT_AFTER = EN.prot_hashes()
assert PROT_AFTER == PROT_BEFORE and all(v['unchanged'] for v in PROT_AFTER.values())
json.dump(dict(reproduction=repro, scale_info=scale_info, fallback=fb, non_le3_layers_identical_to_base=chk,
               protection_before=PROT_BEFORE, protection_after=PROT_AFTER, protection_all_unchanged=True,
               races_with_prev_missing_modeled=len(miss_rids), elapsed_sec=round(time.time() - T0, 1)),
          open(f'{HERE}/_run_info.json', 'w'), ensure_ascii=False, indent=1, default=str)

MM = M[M.layer == '3層合計'].copy()
MM['c'] = MM.apply(lambda r: f"{r.hits}/{r.roi_pct:.2f}/{r.zero}", axis=1)
P = MM.pivot(index='candidate', columns='period', values='c').loc[list(EV.keys()), ['inner_train_2023_2024', 'inner_val_2025', 'train_2023_2025', 'test_2026', 'all_2023_2026']]
print(P.to_string())
print('non le3 identical', all(chk.values()))
print(FB.to_string(index=False))
print(miss[miss.candidate.str.startswith('P2')][['candidate', 'missing_modeled_rows', 'missing_rate_modeled_pct']].to_string(index=False))
log('hybrid done')
