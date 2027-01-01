import json
D='/home/workdir/banma-hyo/validations/pred_20261228_draft'
d=json.load(open(D+'/predictions_20261228.json'))
rs=d['races']
L=[]
L.append('# 12月28日（月）帯広 全12R 予想ドラフト（ばん馬表・現行本番ロジック）\n')
L.append('- 生成日時: 2026年12月27日 04:36 JST（12月28日 1R 発走 13:50 より前）')
L.append('- 位置づけ: ドラフト。本番への保存・公開・デプロイはしていません。')
L.append('- 本番ロジック: GitHub shunpaseli-cloud/banma.hyo main d7c5ac2（12月21日 21:37 JST）の calculateRows をそのまま使用。')
L.append('- 指定の本番リポジトリ /home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo はこのマシンに存在しなかったため、origin/main の読み取り専用複製 prod_snapshot/ を本番として扱いました。')
L.append('- 出走表: 公式PDF（開催ID 0000001801）＋ NAR RaceList / DebaTable 1R〜12R。PDF解析で性齢が欠けた・誤った3頭（8R 3番クリボー＝セン2歳、11R 1番クリスタルイプセ＝牝5歳、11R 8番トワイチロ＝セン7歳）は NAR の値で補正。')
L.append('- point-in-time: 発走前情報のみ使用（オッズ・人気・馬体重・発走後情報は不使用）。\n')
L.append('## 全12R 予想一覧\n')
L.append('| R | レース名 | 層 | 発走(JST) | 頭数 | 予測3頭BOX（順位: 馬番 馬名 / 騎手） | BOX方式 | スコア差 1-2位 / 2-3位 / 3-4位 | 推奨 | 自信度 | 予測水分 |')
L.append('|---|---|---|---|---|---|---|---|---|---|---|')
for r in rs:
    picks=' / '.join(f"{p['rank']}位: {p['umaban']} {p['name']}（{p['jockey']}）" for p in r['picks'])
    L.append(f"| {r['race_no']}R | {r['race_name'].split(' ',1)[1]} | {r['layer']} | {r['post_time_jst']} | {r['field_size']} | {picks} | {r['box_method']} | {r['score_gap_1_2']} / {r['score_gap_2_3']} / {r['score_gap_3_4']} | {'推奨' if r['recommended'] else '見送り'} | {r['confidence']}（{r['confidence_label']}） | {r['moisture_used_pct']}% |")
L.append('\nスコア差は BOX を選んだ方式のスコア（≤3歳: y_signals スコア、≥4歳平場: age4-elo 効用 u）による差です。\n')
L.append('## 3層別内訳\n')
L.append('| 層 | レース数 | 推奨レース |')
L.append('|---|---|---|')
for lay in ['≤3歳','≥4歳平場','重賞']:
    g=[r for r in rs if r['layer']==lay]
    rec=[f"{r['race_no']}R" for r in g if r['recommended']]
    L.append(f"| {lay} | {len(g)} | {', '.join(rec) if rec else 'なし'} |")
L.append('\n## 推奨レース\n')
for r in rs:
    if r['recommended']:
        L.append(f"- {r['race_no']}R（{r['layer']}、{r['post_time_jst']}）: {'-'.join(str(p['umaban']) for p in r['picks'])}（{'・'.join(p['name'] for p in r['picks'])}）、自信度 {r['confidence']}（{r['confidence_label']}）")
L.append('\n## 使用した予測水分と前日帯\n')
L.append('- 使用値: 馬場水分 v2 の朝予測（stage1）。1R〜8R は 2.8%、9R〜12R は 2.7%。参考の v1 は全R 2.4%。')
L.append('- 算出: 正本 /workspace/banma-moisture-state/moisture_prediction_log.json は書き換えず、一時コピー moisture/moisture_prediction_log.work.json 上で moisture_log.py（v1）と moisture_v2.py stage1 を実行。')
L.append('- 根拠: 直前開催 12月21日 12R の公式実測 2.1%、Open-Meteo 予報（12月28日 降水 2.2mm・平均湿度 86%・ET0 0.2、12月26日 降水 15.6mm）、開催間隔 7日。')
L.append(f"- 前日帯（class_up 補正の判定用）: L=2.1（12月21日 12R 公式）、P0=2.2mm、yhat={d['meta']['prevday_band']['yhat']}（{d['meta']['prevday_band']['band']}）。band_prevday.py --dry-run で算出し、本番の band_prevday.json には保存せず各レース入力に付与。")
L.append('- ≥4歳平場 5R（7R・9R・10R・11R・12R）は yhat 1.8〜2.5 のため class_up 補正 w0.25 が適用。≤3歳の heavy class_up（yhat≥2.7）は非適用。\n')
L.append('## 注意点\n')
L.append('- 特徴量履歴（≥4歳 Elo/card、≤3歳 y_signals）は本番の現行状態どおり 12月20日 までで、12月21日の確定結果は未反映です（本番側で履歴更新がまだ行われていないため）。履歴更新後に再計算すると BOX が変わる可能性があります。')
L.append('- 水分値は 12月27日 早朝時点の予報に基づくドラフト値です。12月28日朝の正式な stage1 保存値や、1R 後の stage2 補正で変わる可能性があります。')
L.append('- 出走取消・騎手変更が出た場合は再計算が必要です（取得時点で当日の取消は確認されず）。\n')
L.append('## 本番・保護モデルの確認\n')
L.append('- prod_snapshot HEAD d7c5ac2c6281d86e7e1ac643e6f4aadafaf2a4d8、git status --short は空（無変更）。')
L.append('- learned_model.json e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893（一致）')
L.append('- learned_model_y_signals_p9.json 5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3（一致）')
L.append('- learned_model_rain.json 470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b（一致）')
L.append('- 正本水分ログ sha256 b3819886e0bbe7b87b4a2d7c7638122e865ef221b069779ccf18dd70e841d49b（作業前と同一）。')
open(D+'/report.md','w').write('\n'.join(L)+'\n')
