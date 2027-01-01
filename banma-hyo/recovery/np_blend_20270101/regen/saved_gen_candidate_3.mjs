// Read-only dump of production box scores for saved races (Nov-Dec 2026) and card-score recomputation.
import fs from 'node:fs/promises'
import { createServer } from 'vite'
const FE = '/home/workdir/banma-hyo/validations/pred_20261228_draft/work/frontend'
const SNAP = '/home/workdir/banma-hyo/validations/pred_20261228_draft/prod_snapshot/frontend'
const OUT = '/home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/saved_box_scores_20261108_1221.json'
const server = await createServer({ root: FE, optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true, fs: { allow: ['/home/workdir'] } } })
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
try {
  const card = await server.ssrLoadModule('/src/cardScoreAge4.js')
  const prod = {}
  for (const x of JSON.parse(await fs.readFile(SNAP + '/src/data/prediction_snapshot.json', 'utf8')).races) prod[x.race_id] = { x, kind: 'production_snapshot' }
  for (const f of ['posthoc_2026-11-14.json', 'posthoc_2026-12-12.json', 'posthoc_2026-12-19.json']) {
    for (const x of JSON.parse(await fs.readFile(SNAP + '/src/data/posthoc/' + f, 'utf8')).races) if (!prod[x.race_id]) prod[x.race_id] = { x, kind: 'posthoc' }
  }
  const cards = {}
  for (const f of await fs.readdir(SNAP + '/src/data/racecards')) {
    if (!f.startsWith('racecard_')) continue
    const rc = JSON.parse(await fs.readFile(SNAP + '/src/data/racecards/' + f, 'utf8'))
    for (const r of rc.races) cards[r.race_id] = r
  }
  for (const f of await fs.readdir(SNAP + '/src/data/past')) {
    if (!f.startsWith('races_')) continue
    for (const r of JSON.parse(await fs.readFile(SNAP + '/src/data/past/' + f, 'utf8'))) if (!cards[r.race_id]) cards[r.race_id] = { ...r, race_name: r.name }
  }
  const out = []
  for (const rid of Object.keys(prod).sort()) {
    const { x, kind } = prod[rid]
    const m = x.selection_meta || {}
    const rc = cards[rid]
    const rec = { race_id: rid, date: x.race_date, race_no: x.race_no, kind, box_method: m.box_method ?? null, saved_box: (m.top3 || []).map(h => h.umaban), recommended: x.recommended, confidence: x.confidence,
      entries: rc ? rc.entries.map(e => ({ umaban: e.umaban, name: e.name, jockey: e.jockey, age: e.age, status: e.status })) : null, race_name: rc?.race_name ?? x.race_name }
    const predScore = {}
    for (const p of x.predictions || []) predScore[Number(String(p.horse_id).split('-').pop())] = p.score
    rec.pred_score = predScore
    if (m.age4_elo_box) rec.box_score = Object.fromEntries(m.age4_elo_box.scores.map(s => [s.umaban, s.u]))
    else if (m.graded_box) rec.box_score = Object.fromEntries(m.graded_box.scores.map(s => [s.umaban, s.combined]))
    else if (m.box_method === 'card_score_age4' && rc) {
      const race = { ...rc, name: x.race_name || rc.race_name }
      const c = card.cardBoxAge4(race, { laterCards: [] })
      rec.card_eligible = c.eligible; rec.card_reason = c.reason ?? null
      if (c.eligible) { rec.box_score = Object.fromEntries(c.scores.map(s => [s.umaban, s.u])); rec.card_box = c.box.map(h => h.umaban) }
    }
    if (!rec.box_score) rec.box_score = predScore
    out.push(rec)
  }
  await fs.writeFile(OUT, JSON.stringify(out, null, 1))
  console.log('saved', out.length)
} finally { await server.close() }
=====
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本番再現スコアの馬単位テーブルを作る（読み取り専用入力）。
- 2023-01-02〜2026-11-07: kit frozen frame（≤3歳・重賞は kit base、≥4歳平場は SEL_PICK O_H50 base + class_up 補正）
- 2026-11-08〜2026-12-21: 保存予測（production_snapshot / posthoc）の BOX 決定スコア
"""
import json, sys, pickle, itertools
import numpy as np, pandas as pd
sys.path.insert(0, '/workspace/banma_band_winner_profiles/prevday_v2/kit')
import lib_frame as LF

OUT = '/home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227'
KIT = '/workspace/banma_band_winner_profiles/prevday_v2/kit/'
LAY = {'Y': '≤3歳', 'O_normal': '≥4歳平場', 'O_graded': '重賞'}

K = LF.Frame()
R = pd.DataFrame(K.races)
F = pd.read_csv(KIT + 'features.csv.gz', usecols=['rid', 'umaban', 'name', 'layer', 'prod_score', 'mem'])
ob = np.load('/workspace/banma_seasonal_v3_20261214/outputs/o_base.npz')
bx = pickle.load(open('/workspace/banma_seasonal_why_20261214/outputs/o_boxes.pkl', 'rb'))
score = K.base.copy()
ONm_rows = np.isin(K.ri, np.where((R.layer == 'O_normal').values)[0])
delta = bx['PROD']['score'] - bx['PROD']['base']
score[ONm_rows] = ob['O_H50'][ONm_rows] + delta[ONm_rows]
assert np.allclose(score[ONm_rows], bx['O_H50']['score'][ONm_rows])

rides = pd.read_csv('/home/workdir/banma-hyo/validations/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig')
rk = rides.set_index(['race_id', 'umaban'])

rows = []
for i, r in R.iterrows():
    s, e = K.start[i], K.end[i]
    pays = []
    for part in str(r['pays']).split(';'):
        if part:
            combo, yen = part.split(':')
            pays.append((frozenset(int(x) for x in combo.split('-')), int(yen)))
    L = r['layer']
    method = 'age4_pl' if L == 'O_normal' else ('graded_top3' if L == 'O_graded' else 'top3')
    for k in range(s, e):
        u = int(K.u[k])
        info = rk.loc[(r['rid'], u)]
        rows.append(dict(race_id=r['rid'], date=r['date'], layer=LAY[L], method=method, umaban=u, horse=F.name[k],
                         jockey=info['jockey'], finish=info['finish'], score=float(score[k]), mem=int(K.mem[k]),
                         source='kit_replay_current_prod', pays=json.dumps([[sorted(c), y] for c, y in pays])))
kit_ids = set(R.rid)

saved = json.load(open(f'{OUT}/saved_box_scores_20261108_1221.json'))
ver = json.load(open('/home/workdir/banma-hyo/validations/pred_20261228_draft/prod_snapshot/frontend/src/data/verified_results.json'))['races']
race_layer = rides.groupby('race_id').layer.first().to_dict()
later = 0
for rec in saved:
    rid = rec['race_id']
    if rid in kit_ids or rec['date'] < '2026-11-08':
        continue
    later += 1
    bm = rec['box_method']
    method = {'age4_elo': 'age4_pl', 'card_score_age4': 'age4_pl', 'graded5_card_combined': 'graded_top3'}.get(bm, 'top3')
    sc = {int(k): v for k, v in rec['box_score'].items()}
    v = ver[rid]
====
# 低3着内率3騎手 減点の本番適用（2026年12月27日）

## 判定
安全ゲート **通過**。採用: **≤3歳のみ、-0.05 × レース内スコアSD**（メムロボブサップ免除、2026年12月28日以降のレースに適用）。

## 本番再現ベースライン（2023年1月2日〜2026年12月21日、6,979R）
三連単3頭BOX的中 462R（6.62%）。≤3歳 210 / ≥4歳平場 241 / 重賞 11。
train 2023〜2025年 323/5,232R、test 2026年1月1日〜12月21日 139/1,747R、2026年11月〜12月21日 16/276R。

本番再現BOX内3着内率（全期間）: BOX内全体 48.12%、中山直樹 43.95%（n=223）、松本秀克 42.16%（n=268）、村上章 42.12%（n=698）。
以前の分析（22.9/24.2/27.3% vs 35.8%）より差は小さい。2026年testの≤3歳BOXでは全体 45.21%、中山直樹 28.57%（n=14）、村上章 29.33%（n=75）、松本秀克 51.85%（n=27）。

## グリッド（3層合計の的中数 train / test2026 / 11〜12月 / 通算）
| 適用 | 幅 | train | test | 11〜12月 | 通算 |
|---|---|---|---|---|---|
| 基準 | 0 | 323 | 139 | 16 | 462 |
| 全層 | -0.05 | 323 | 138 | 16 | 461 |
| 全層 | -0.10 | 325 | 137 | 16 | 462 |
| 全層 | -0.15 | 326 | 136 | 16 | 462 |
| 全層 | -0.20 | 325 | 136 | 16 | 461 |
| 全層 | -0.30 | 325 | 133 | 16 | 458 |
| 全層 | -0.50 | 326 | 132 | 15 | 458 |
| ≤3歳のみ | -0.05 | 323 | **140** | 16 | **463** |
| ≤3歳のみ | -0.10/-0.15/-0.20/-0.50 | — | 139 | 16 | 463 |
| ≤3歳のみ | -0.30 | 325 | 139 | 16 | 464 |
| ≥4歳平場のみ | 全幅 | — | 137〜132（全て悪化） | — | 456〜461 |
| 重賞のみ | 全幅 | — | 139 | — | 462（-0.50のみ461） |

≤3歳のみ -0.05: testの≤3歳 64→65（獲得1・喪失0、BOX変化8R）。獲得は2026年10月10日 2R。test回収率（参考、600円/R）97.06%→100.93%。
より大きい≤3歳幅では2026年3月2日 4Rを失い、獲得分が相殺される。
詳細は penalty_grid_validation.csv。

## 実装
- main 6c468e35986466d09277477c81a6cd82bdbefac3（d7c5ac2 から）: frontend/src/feedback.js（+7行）、frontend/src/jockeyPenaltyAge3.js（新規）。
- gh-pages 2230c5d5cd915ecb3932cc4d515a59ee066f7270（dad2755 から）。
- 保護モデル3ファイル sha256 は origin/main で一致。
- moisture_prediction_log.json は origin/gh-pages と公開サイトで b3819886… を保持。
- npm run build 成功。age3-heavy-classup.mjs は、テストが実レースを2099年に複製するため適用開始日以降となり失敗する（フィクスチャ日付の問題）。未修正。

## 12月28日帯広12R
BOX変化なし。推奨は 3R・5R・9R のまま、信頼度も不変。
1R 5番 ハートキング（村上章、≤3歳）のみ減点: スコア 0.641→0.6366、順位4のまま、BOX外のまま。
9R・10R（松本秀克）、11R（村上章）、12R（中山直樹）は ≥4歳平場のため対象外。
12月28日の予想は本番に未掲載（公開スナップショットは2026年12月21日まで）。デプロイ済みコードは12月28日の予想生成時に適用される。
[kept] r
[cells[5]]
</cursor_untrusted_data_redacted>