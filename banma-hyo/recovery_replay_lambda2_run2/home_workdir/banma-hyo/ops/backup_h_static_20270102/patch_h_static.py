# 静的H（B/C）の組み込みパッチ。編集前の複製は同じフォルダ（SHA256SUMS）。
p='/home/workdir/banma-hyo/ops/run_prod_prediction_save.sh'
s=open(p).read()
anchor="# 2027年1月1日追加: 重賞自信度フィルタと雨帯×slow×4頭目（補う版）。既存の保存処理の後に実行。"
add='''# 2027年1月1日 21:10 追加（ユーザー指示 20:51〜20:58）: 静的H（H_prev_all3、11月7日凍結・特徴量延長）を毎朝作り（ops/h_daily/run_h_daily.py）、
# その上に B（乾F1＋雨帯合議R1＋重H）と C（乾F1＋それ以外H）の両案のBOXを prod/<YYYYMMDD>/h_static_boxes.csv に書く（ops/prod/h_static_apply.py）。
# 設定 ops/prod/h_static_prod.json の enabled=false の間は記録だけ（最終BOXは consensus_rain_boxes.csv のまま）。enabled=true で variant の box が本番の最終BOX。
if [ -f "$GRADED_PROD/races.csv" ]; then
  HDO=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/h_daily/run_h_daily.py" --date "$D" --prod-dir "$GRADED_PROD" 2>>"$LOG"); HD_RC=$?
  echo "$HDO" | tee -a "$LOG"
  HSA=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/h_static_apply.py" --date "$D" --mode live --prod-dir "$GRADED_PROD" 2>>"$LOG"); HS_RC=$?
  echo "$HSA" | tee -a "$LOG"
  HS_EN=$(python3 -c 'import json;print(int(bool(json.load(open("/home/workdir/banma-hyo/ops/prod/h_static_prod.json")).get("enabled"))))' 2>/dev/null || echo 0)
  if [ "$HS_EN" = "1" ] && [ "$RC" -eq 0 ] && { [ "$HD_RC" -ne 0 ] || [ "$HS_RC" -ne 0 ]; }; then RC=13; fi
fi
'''
assert anchor in s and 'h_static_apply.py' not in s
s=s.replace(anchor, add+anchor,1); open(p,'w').write(s)
p='/home/workdir/banma-hyo/ops/prod/settle.py'
s=open(p).read()
anchor="    else: skipped.append('prod: 保存なし')\n    b1p"
add='''        # 2027年1月1日 21:10 追加: 静的H土台の両案（B・C）を影として精算。enabled=true の日は box 列が本番の最終BOX（=prod_H_prev_all3）。
        hp = root / 'prod' / DN / 'h_static_boxes.csv'
        if hp.exists():
            HS = {r['race_id']: r for r in rcsv(hp)}
            for v in ('B', 'C'):
                systems[f'shadow_h_static_{v}'] = [(rid, lay, boxset(HS[rid][f'box_{v}']) if rid in HS and HS[rid].get(f'box_{v}') else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
            if any(r.get('box_source', '').startswith('h_static_') for r in HS.values()):
                systems['shadow_pre_h_static'] = [(rid, lay, bx) for rid, lay, bx in systems['prod_H_prev_all3']]
                systems['prod_H_prev_all3'] = [(rid, lay, boxset(HS[rid]['box']) if rid in HS and HS[rid].get('box') else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
'''
assert anchor in s and 'h_static_boxes' not in s
s=s.replace(anchor, add+anchor,1); open(p,'w').write(s)
print('patched')
