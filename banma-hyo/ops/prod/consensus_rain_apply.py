#!/usr/bin/env python3
"""本番BOXの雨帯合議（2027年1月1日 19:37 ユーザー承認「本番に反映して」）。
朝の保存で本番保存（prod_predict.py）と重賞差し替え（graded_p4_apply.py、固定馬ガード込み）の後に実行する。
上から順に:
 1. 重賞は graded_p4_boxes.csv の box（再建 P4＋固定馬ガード）のまま。合議は使わない。
 2. 重賞以外で、朝の水分 moisture_model_pct が 1.8 以上 3.0 未満のレースは合議BOX R1（Borda）。
 3. それ以外は本番アプリのBOX（graded_p4_boxes.csv の box、無ければ races.csv の box）。
見送りは作らない。自信度・推奨は本番のまま。
R1（validations/consensus_box_20270101/evaluate.py と同じ式）:
 基準順位 rb = 本番アプリの順位（BOXの3頭を box_rank_order の順で1〜3位、残りを pred_rank 昇順、同順は馬番昇順）。
   ※検証の基準は H_prev_all3（model_rank、BOX＝上位3頭）。毎朝の H_prev_all3 は作れないため本番アプリで代用。
 再建順位 rp = share_for_lambda/daily_<YYYYMMDD>/horse_scores.csv の score 降順、同点は馬番昇順（毎日の share は NP_blend。検証は P4_layer_rule）。
 borda = rb + rp。borda 昇順、同点は rb 昇順、さらに同じなら馬番昇順で上位3頭。
層: 本番の layer が重賞でも、再建 share の layer が重賞でなく、かつ重賞差し替えが行われていないレース（例: 名前に「ばんえい記念」を含む平場）は、再建の層で扱う。
出力（新規のみ、既存は上書きしない）:
 <prod_dir>/consensus_rain_boxes.csv, consensus_rain_manifest.json … 本番の最終BOX（box 列）
[14,235 chars — full output in outputs[3] (this session; oldest evicted); filter/slice in code instead of printing raw payloads]
    if not fin_csv.exists():
        fin_dir.mkdir(parents=True, exist_ok=True)
        wcsv_x(fin_csv, rows)
        wjson_x(fin_dir / 'consensus_rain_manifest.json', {**meta, 'kind': 'prod_final_consensus_rain',
                 'rule': cfg['rule'], 'note': 'box 列が本番の最終BOX。cur_box 列が今の本番のやり方（影 shadow_current_prod と同じ）。自信度・推奨は本番のまま。'})
        res['final'] = str(fin_csv)
    if not shadow_dir.exists():
        tmp = out_root / SHADOW_KIND / f'.{DN}.tmp_{t.strftime("%H%M%S_%f")}'; tmp.mkdir(parents=True)
        srows = [{'date': D, 'race_id': r['race_id'], 'race_no': r['race_no'], 'post_time': r['post_time'], 'race_name': r['race_name'],
                  'layer': r['layer'], 'moisture_pre_start': r['moisture_pct'], 'rain_band': r['rain_band'],
                  'decision': '本番3頭BOX（今のやり方）', 'box': r['cur_box'], 'box_source': r['cur_box_source'],
                  'prod_new_box': r['box'], 'changed_in_prod': r['changed'], 'points': 6, 'stake_yen': 600} for r in rows]
        wcsv_x(tmp / 'races.csv', srows)
        wjson_x(tmp / 'manifest.json', {**meta, 'kind': SHADOW_KIND,
                 'rule': '今の本番のやり方のBOX（本番アプリ。重賞は再建P4差し替え＋固定馬ガード）。雨帯合議を本番に入れた後の比較用の影。見送りなし。',
                 'policy': '発走前の保存済み本番予想のみ使用。記録専用。書き込み一回きり。公開しない。'})
        os.rename(tmp, shadow_dir); res['shadow'] = str(shadow_dir)
    if a.copy_data_ro_after and a.mode == 'live':
        dd = DATA_RO / f'prod_scores_{DN}'
        if dd.is_dir():
            for f in ['consensus_rain_boxes.csv', 'consensus_rain_manifest.json']:
                if not (dd / f).exists(): shutil.copy2(fin_dir / f, dd / f)
    print(json.dumps(res, ensure_ascii=False)); return 0

if __name__ == '__main__': sys.exit(main())
