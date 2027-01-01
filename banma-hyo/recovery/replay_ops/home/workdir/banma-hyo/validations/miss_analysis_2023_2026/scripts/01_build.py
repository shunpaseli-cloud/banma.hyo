#!/usr/bin/env python3
"""01_build.py — 2023-01-02〜2026-12-21 のレース単位・馬単位テーブルを作る（全入力は読み取りのみ）。
系列A: 現行本番（SEL_PICK）リプレイ 2023-01-02〜2026-12-20 = high_moisture_3pct_analysis_20261220/work/race_table.csv の box_prod。
        2026-12-21 は公開保存BOX（slump_29feat_20261221 で再現と一致を確認済み）。
系列B: 公開保存版 2026-11-06〜2026-12-21 = slump_29feat_20261221/work/published_races.csv（発走前保存とは限らない。timing列）。
29特徴: k_top3mass_forward_20261220/work/horse_rows_ext.json（本番 learnCore.js の featureVec を 2022年から日次更新で再現。est_moist=前レース公式水分LAG）。
"""
import json, numpy as np, pandas as pd
B = '/home/workdir/banma-hyo/validations/'
OUT = B + 'miss_analysis_2023_2026/work/'
DS = '/home/workdir/banma-hyo/data/banei_dataset_2023_20261214/'
REPO = B + 'sel_pick_deploy_20261217/repo/frontend/public/'

rt = pd.read_csv(B + 'high_moisture_3pct_analysis_20261220/work/race_table.csv')
rl = pd.read_csv(B + 'slump_29feat_20261221/work/race_level_oct_dec21.csv')
pub = pd.read_csv(B + 'slump_29feat_20261221/work/published_races.csv')
L21 = json.load(open(B + 'k_top3mass_forward_20261220/work/layers_new.json'))

R = rt[['rid', 'date', 'layer', 'official', 'LAG', 'S2_eff', 'yhat', 'top3', 'box_prod', 'hit_prod', 'pay_prod', 'prod_component', 'snap_box']].copy()
R = R.rename(columns={'box_prod': 'box', 'hit_prod': 'hit', 'pay_prod': 'pay'})
# 12/20 の払戻は race_table で欠落 → slump の race_level（verified-results 由来）で補完
p20 = rl.set_index('rid').pay_repro
m20 = R.pay.isna()
R.loc[m20, 'pay'] = R.loc[m20, 'rid'].map(p20)
# 12/21 追加
d21 = rl[rl.date == '2026-12-21']
add = []
for _, r in d21.iterrows():
    p = pub[pub.rid == r.rid].iloc[0]
    add.append(dict(rid=r.rid, date=r.date, layer=L21[r.rid], official=r.official, LAG=np.nan, S2_eff=np.nan,
                    yhat=np.nan, top3=p.top3, box=r.box_repro, hit=r.hit_repro, pay=r.pay_repro, prod_component=np.nan, snap_box=r.box_pub))
R = pd.concat([R, pd.DataFrame(add)], ignore_index=True)
bp = json.load(open(B + 'sel_pick_deploy_20261217/repo/frontend/public/band_prevday.json'))['days']
if bp.get('2026-12-21', {}).get('yhat') is not None:
    R.loc[R.date == '2026-12-21', 'yhat'] = float(bp['2026-12-21']['yhat'])
# LAG for 12/21 = 12/20 official（前レースの公式水分）
lag21 = R[R.date == '2026-12-20'].official.iloc[0]
R.loc[R.date == '2026-12-21', 'LAG'] = lag21
R = R.sort_values('rid').reset_index(drop=True)

# ---- 馬ごとの着順
H = []
lh = pd.read_csv(DS + 'labels_results_horse.csv', low_memory=False)
lh = lh[lh.rid.isin(set(R.rid))]
H.append(pd.DataFrame(dict(rid=lh.rid, no=lh.horse_no.astype(int), finish=pd.to_numeric(lh.label_finish, errors='coerce'), status=lh.label_status)))
ep = pd.read_csv(DS + 'entries_pre.csv', usecols=['rid', 'horse_no', 'name', 'sled_weight_kg', 'age', 'sex', 'gate'])
bw = pd.read_csv(DS + 'entries_raceday_bodyweight.csv', usecols=['rid', 'horse_no', 'raceday_body_weight_kg', 'raceday_body_weight_change_kg'])
ent = ep.merge(bw, on=['rid', 'horse_no'], how='left').rename(columns={'horse_no': 'no'})
V = json.load(open(REPO + 'verified-results.json'))['races']
hv = []
for rid, v in V.items():
    if rid[:8] >= '20261220':
        for f in v['finishes']:
            hv.append(dict(rid=rid, no=int(f['umaban']), finish=f.get('finish') if isinstance(f.get('finish'), (int, float)) else np.nan, status=f.get('status')))
H.append(pd.DataFrame(hv))
FH = pd.concat(H, ignore_index=True)
FH = FH[FH.rid.isin(set(R.rid))]
# 出走表（12/20以降）は canonical ext から
C = {r['race_id']: r for r in json.load(open(B + 'k_top3mass_forward_20261220/work/canonical_races_ext.json'))}
ee = []
for rid in R.rid:
    if rid[:8] >= '20261220' and rid in C:
        for e in C[rid]['entries']:
            ee.append(dict(rid=rid, no=int(e['umaban']), name=e['name'], sled_weight_kg=e.get('sled_weight'), age=e.get('age'), sex=e.get('sex'), gate=e.get('gate'),
                           raceday_body_weight_kg=e.get('body_weight'), raceday_body_weight_change_kg=np.nan))
ent = pd.concat([ent[ent.rid.isin(set(R.rid))], pd.DataFrame(ee)], ignore_index=True)

# ---- 29特徴
HR = json.load(open(B + 'k_top3mass_forward_20261220/work/horse_rows_ext.json'))
feat = HR['features']
fr = pd.DataFrame(HR['rows'])
fr = fr[fr.rid.isin(set(R.rid))].reset_index(drop=True)
X = pd.DataFrame(fr.x.tolist(), columns=feat)
F = pd.concat([fr[['rid', 'u', 'mem', 'hs', 'm']].rename(columns={'u': 'no'}), X], axis=1)

# ---- 本番スコア（接戦度用）
z = np.load(B + 'y_heavyint_forward_20261220/work/y_walk_ext_20261221.npz', allow_pickle=True)
Y = pd.DataFrame(dict(rid=z['rid'], no=z['u'], N=z['N'], Rr=z['R'], Hh=z['H'], mem=z['mem'], hs=z['hs']))
lay = dict(zip(R.rid, R.layer)); comp = dict(zip(R.rid, R.prod_component))
Y = Y[Y.rid.isin(set(R.rid)) & (Y.rid.map(lay) == 'Y')].copy()
def ysc(r):
    raw = r.N.copy()
    c = r.rid.map(comp)
    raw = np.where((c == 'rain') & np.isfinite(r.Rr), r.Rr, raw)
    raw = np.where((c == 'heavy') & np.isfinite(r.Hh), r.Hh, raw)
    return np.maximum(raw, 0.001) - np.where(r.mem == 1, 0.0, 0.05 * np.minimum(r.hs, 3.0))
Y['score'] = ysc(Y)
OS = json.load(open(B + 'k_top3mass_forward_20261220/work/o_scores_ext_20261221.json'))['PROD']
O = pd.DataFrame([dict(rid=rid, no=int(u), score=s) for rid, dd in OS.items() if rid in lay and lay[rid] != 'Y' for u, s in dd.items()])
S = pd.concat([Y[['rid', 'no', 'score']], O], ignore_index=True)

# ---- 予測順位
RK = pd.read_csv(B + 'high_moisture_3pct_analysis_20261220/work/horse_ranks.csv', usecols=['rid', 'no', 'prod_rank'])
P = {x['race_id']: x for x in json.load(open(REPO + 'confidence-results.json'))['races']}
for d in ['2026-11-14', '2026-12-12', '2026-12-19']:
    for x in json.load(open(REPO + f'posthoc/posthoc_{d}.json'))['races']:
        P.setdefault(x['race_id'], x)
pr = []
for rid, x in P.items():
    for p in x['predictions']:
        pr.append(dict(rid=rid, no=int(p['horse_id'].split('-')[-1]), pub_rank=p.get('pred_rank'), pub_score=p.get('finish_score')))
PR = pd.DataFrame(pr)

horse = F.merge(FH, on=['rid', 'no'], how='left').merge(ent.drop_duplicates(['rid', 'no']), on=['rid', 'no'], how='left')
horse = horse.merge(S.drop_duplicates(['rid', 'no']), on=['rid', 'no'], how='left').merge(RK, on=['rid', 'no'], how='left').merge(PR, on=['rid', 'no'], how='left')
horse['layer'] = horse.rid.map(lay)
# 重賞の順位: 2026-11-06以降の公開保存 pred_rank のみ
horse.loc[(horse.layer == 'O_graded') & horse.rid.isin(set(PR.rid)), 'prod_rank'] = horse.loc[(horse.layer == 'O_graded') & horse.rid.isin(set(PR.rid)), 'pub_rank']
# 12/21 は再現順位が無い → 公開保存 pred_rank（12/21 は再現BOXと公開BOXが一致）
m21 = horse.rid.str[:8] == '20261221'
horse.loc[m21, 'prod_rank'] = horse.loc[m21, 'pub_rank']

R.to_csv(OUT + 'races_A.csv', index=False)
horse.to_csv(OUT + 'horses.csv', index=False)
pub.to_csv(OUT + 'published_B.csv', index=False)
print('races', len(R), R.date.min(), R.date.max(), 'hits', R.hit.sum(), 'paynan', R.pay.isna().sum())
print(R.groupby(R.date.str[:4]).agg(n=('rid', 'size'), hit=('hit', 'sum')))
print('horses', len(horse), 'finish missing', horse.finish.isna().sum(), horse[horse.finish.isna()].status.value_counts().to_dict())
print('rank missing races', sorted(set(R.rid) - set(horse[horse.prod_rank.notna()].rid))[:5], len(set(R.rid) - set(horse[horse.prod_rank.notna()].rid)))
print('score missing races', len(set(R.rid) - set(horse[horse.score.notna()].rid)))
print('feature rows per race vs entries', (horse.groupby('rid').size()).describe())
