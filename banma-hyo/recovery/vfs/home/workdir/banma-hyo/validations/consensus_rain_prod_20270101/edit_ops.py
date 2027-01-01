
import re, pathlib
B=pathlib.Path('/home/workdir/banma-hyo/ops')
p=B/'run_prod_prediction_save.sh'; s=p.read_text()
anchor='# 2027年1月1日追加: 重賞自信度フィルタと雨帯×slow×4頭目（補う版）。既存の保存処理の後に実行。'
assert s.count(anchor)==1
add='''# 2027年1月1日 19:37 ユーザー承認「本番に反映して」: 重賞以外で朝の水分が雨帯（1.8以上3.0未満）のレースは合議BOX R1 を本番の最終BOXにする
# （prod/<YYYYMMDD>/consensus_rain_boxes.csv の box 列。重賞は graded_p4_boxes.csv のまま）。今のやり方のBOXは影 shadow_records/shadow_current_prod/<YYYYMMDD>/ に保存。
# 再建 share が無いときは最大 BANMA_CONSENSUS_WAIT_SEC 秒（既定1500）待つ。本番保存そのものは止めない。設定は ops/prod/consensus_rain_prod.json（enabled / disabled_layers）。
if [ -f "$GRADED_PROD/races.csv" ]; then
  CRS=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/consensus_rain_apply.py" --date "$D" --mode live --prod-dir "$GRADED_PROD" --copy-data-ro-after 2>>"$LOG"); CRS_RC=$?
  echo "$CRS" | tee -a "$LOG"
  if [ "$RC" -eq 0 ] && [ "$CRS_RC" -ne 0 ]; then RC=$CRS_RC; fi
fi
'''
s=s.replace(anchor, add+anchor); p.write_text(s)
p=B/'run_shadow_settle.sh'; s=p.read_text()
a2='SETTLE_RC=$?\n'
assert s.count(a2)==1
s=s.replace(a2, a2+'''# 2027年1月1日 19:37 追加: 雨帯合議の本番（新）と影 shadow_current_prod を精算し、ロールバック条件を判定（満たせば翌朝から今のやり方に戻す）。
PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/consensus_rain_settle.py" --date "$D" || echo '{"status":"consensus_rain_settle_failed"}'
''')
p.write_text(s)
p=B/'prod/settle.py'; s=p.read_text()
a3="        else: skipped.append('重賞P4差し替え: graded_p4_boxes.csv なし（本番は差し替え前のBOXで精算）')\n"
assert s.count(a3)==1
s=s.replace(a3, a3+'''        # 2027年1月1日 19:37 ユーザー承認「本番に反映して」: 雨帯合議を入れた日は、本番＝consensus_rain_boxes.csv の box、
        # 影 shadow_current_prod＝同ファイルの cur_box（今のやり方: 本番アプリ＋重賞P4差し替え＋固定馬ガード）で精算する。
        cp = root / 'prod' / DN / 'consensus_rain_boxes.csv'
        if cp.exists():
            CR = {r['race_id']: r for r in rcsv(cp)}
            systems['shadow_current_prod'] = [(rid, lay, boxset(CR[rid]['cur_box']) if rid in CR else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
            systems['prod_H_prev_all3'] = [(rid, lay, boxset(CR[rid]['box']) if rid in CR else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
''')
p.write_text(s)
print('edited')
