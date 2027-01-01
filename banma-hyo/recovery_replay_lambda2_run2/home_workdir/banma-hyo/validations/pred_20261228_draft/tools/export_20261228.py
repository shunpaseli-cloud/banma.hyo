import json, csv, hashlib
D = '/home/workdir/banma-hyo/validations/pred_20261228_draft'
raw = json.load(open(D + '/pred_rows_20261228_raw.json'))
rows = raw['rows']
inp = {r['race_id']: r for r in json.load(open(D + '/races_20261228_input.json'))}
log = json.load(open(D + '/moisture/moisture_prediction_log.work.json'))
band = json.load(open(D + '/moisture/band_prevday_20261228_dryrun.json'))
DISPLAY = {11: '帯広11R 第１６回 地吹雪賞３歳以上選抜定量'}
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()

out = []
for x in sorted(rows, key=lambda r: r['race_no']):
    m = x['selection_meta']; rid = x['race_id']; race = inp[rid]
    ent = {e['umaban']: e for e in race['entries']}
    ages = [e['age'] for e in race['entries']]
    layer = '重賞' if m.get('is_graded_race') else ('≥4歳平場' if all(a >= 4 for a in ages) else '≤3歳')
    box = [h['umaban'] for h in m['top3']]
    method = m.get('box_method')
    if method == 'age4_elo':
        score = {s['umaban']: s['u'] for s in m['age4_elo_box']['scores']}
        order = [s['umaban'] for s in sorted(m['age4_elo_box']['scores'], key=lambda s: -s['u'])]
        score_kind = 'age4_elo 効用 u（class_up 補正後）'
    else:
        score = {ent_id['umaban']: p['score'] for p in x['predictions'] for ent_id in race['entries'] if ent_id['horse_id'] == p['horse_id']}
        order = [u for u, _ in sorted(score.items(), key=lambda kv: -kv[1])]
        score_kind = 'y_signals スコア'
    assert order[:3] == box, (rid, order[:3], box)
    fourth = order[3] if len(order) > 3 else None
    lr = log['races'][rid]
    picks = []
    for i, u in enumerate(box):
        e = ent[u]
        picks.append(dict(rank=i + 1, umaban=u, name=e['name'], jockey=e['jockey'], box_score=round(score[u], 4),
                          score_29=m['top3'][i].get('score'),
                          gap_from_prev=None if i == 0 else round(score[box[i-1]] - score[u], 4)))
    cu = m.get('age4_classup_wet') or {}
    out.append(dict(
        race_no=x['race_no'], race_id=rid, race_name=DISPLAY.get(x['race_no'], x['race_name']), race_name_model_input=x['race_name'],
        post_time_jst=race['post_time'], layer=layer, field_size=m.get('field_size'),
        moisture_used_pct=x['moisture'].get('model_selection_pct'), moisture_source=x['moisture'].get('source'),
        moisture_v2_stage=x['moisture'].get('v2', {}).get('stage'),
        moisture_v1_pct=lr.get('predicted_moisture'), moisture_v2_stage1_pct=(lr.get('v2') or {}).get('stage1', {}).get('value'),
        box_method=method, box_method_version=m.get('age4_elo_version') if method == 'age4_elo' else None,
        box_score_kind=score_kind, picks=picks,
        box_umaban='-'.join(str(u) for u in box),
        score_gap_1_2=round(score[box[0]] - score[box[1]], 4), score_gap_2_3=round(score[box[1]] - score[box[2]], 4),
        score_gap_1_3=round(score[box[0]] - score[box[2]], 4),
        fourth_umaban=fourth, fourth_name=ent[fourth]['name'] if fourth else None,
        score_gap_3_4=round(score[box[2]] - score[fourth], 4) if fourth else None,
        recommended=x['recommended'], confidence=x['confidence'], confidence_label=m.get('confidence_label'),
        gate_reason=m.get('gate_reason'), axis=dict(umaban=m['axis']['umaban'], name=m['axis']['name'], past_form=m['axis'].get('past_form')),
        classup_applied=cu.get('applied'), classup_version=cu.get('version'), classup_w=cu.get('w'),
        age3_classup_heavy_applied=bool(m.get('age3_classup_heavy')),
        tickets=x['tickets'], snapshot_timing=x['snapshot_timing'], prediction_status=x['prediction_status'],
    ))

meta = dict(
    target_date='2026-12-28', venue='帯広', generated_at_jst=raw['generated'], status='draft（本番未保存・未公開）',
    production_logic='GitHub shunpaseli-cloud/banma.hyo main d7c5ac2（12月21日 21:37 JST）の calculateRows をそのまま使用',
    production_repo_note='指定パス /home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo は存在しないため、origin/main の読み取り専用複製 prod_snapshot を本番として扱った',
    card_sources=['https://banei-keiba.or.jp/data/shpdf/000000/18/0000001801/run1.pdf', 'https://banei-keiba.or.jp/data/shpdf/000000/18/0000001801/run2.pdf',
                  'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceList?k_raceDate=2026%2f12%2f28&k_babaCode=3',
                  'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/DebaTable?k_raceDate=2026%2F12%2F28&k_raceNo=1..12&k_babaCode=3'],
    card_fixes=['8R 3番クリボー: PDFで性齢欠落 → NAR セン2歳', '11R 1番クリスタルイプセ: PDF解析誤り（セ/480） → NAR 牝5歳', '11R 8番トワイチロ: PDFで性齢欠落 → NAR セン7歳'],
    moisture=dict(used='v2 stage1（一時コピー上で 2026-12-27 04:3x JST に算出。正本ログには未保存）',
                  v1_pct=2.4, stage1={r['race_id']: r['moisture_v2_stage1_pct'] for r in out},
                  basis='直前開催 12月21日 12R 公式実測 2.1%、Open-Meteo 予報 12月28日 降水 2.2mm・湿度 86%・ET0 0.2、12月26日 降水 15.6mm、間隔 7日'),
    prevday_band=dict(L=band['L'], L_date=band['L_date'], P0_mm=band['P0_mm'], yhat=band['yhat'], band=band['band'],
                      note='band_prevday.py --dry-run で算出。本番 band_prevday.json には保存せず、各レース入力の band_prevday として渡した'),
    history_note='≥4歳 Elo/card 履歴と ≤3歳 y_signals 履歴は本番の現行状態どおり 12月20日 まで。12月21日の確定結果は特徴量履歴に未反映（本番側で履歴更新が未実施）',
    point_in_time='発走前情報のみ（出走表・気象予報・前日帯・過去の公式結果）。オッズ・人気・馬体重・発走後情報は不使用',
)
json.dump(dict(meta=meta, races=out), open(D + '/predictions_20261228.json', 'w'), ensure_ascii=False, indent=1)

cols = ['race_no', 'race_name', 'post_time_jst', 'layer', 'field_size', 'moisture_used_pct', 'moisture_v2_stage', 'box_method', 'box_umaban']
for i in (1, 2, 3):
    cols += [f'pick{i}_umaban', f'pick{i}_name', f'pick{i}_jockey', f'pick{i}_box_score']
cols += ['score_gap_1_2', 'score_gap_2_3', 'score_gap_1_3', 'fourth_umaban', 'score_gap_3_4', 'recommended', 'confidence', 'confidence_label', 'gate_reason', 'classup_applied']
with open(D + '/predictions_20261228.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(cols)
    for r in out:
        row = [r[c] for c in cols[:9]]
        for p in r['picks']: row += [p['umaban'], p['name'], p['jockey'], p['box_score']]
        row += [r[c] for c in cols[21:]]
        w.writerow(row)
for r in out:
    print(r['race_no'], r['layer'], r['post_time_jst'], r['field_size'], r['box_umaban'], [(p['umaban'], p['name'], p['jockey'], p['box_score']) for p in r['picks']], r['score_gap_1_2'], r['score_gap_2_3'], r['score_gap_3_4'], r['recommended'], r['confidence'], r['moisture_used_pct'])
