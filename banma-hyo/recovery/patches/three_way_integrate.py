from pathlib import Path
p=Path('/home/workdir/banma-hyo/ops/run_shadow_settle.sh')
b=Path('/home/workdir/banma-hyo/ops/backup_3way_20270101/run_shadow_settle.sh')
assert p.read_bytes()==b.read_bytes(), 'wrapper changed since backup'
s=p.read_text()
marker='if [ "$SETTLE_RC" -ne 0 ]; then exit "$SETTLE_RC"; fi\nexit "$ADDED_RC"\n'
assert s.endswith(marker)
add='''# 2027年1月2日から: 夜の精算後に本番・影 shadow_current_prod・再建の3系統比較表を作成する。
# 比較表は shadow_records/three_way/。再建側 share_from_lambda/ には着順・配当・再建自身の成績だけを共有する。
THREE_RC=0
PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/three_way_settle.py" --date "$D" --wrapper || { echo '{"status":"three_way_settle_failed"}'; THREE_RC=10; }
if [ "$SETTLE_RC" -ne 0 ]; then exit "$SETTLE_RC"; fi
if [ "$ADDED_RC" -ne 0 ]; then exit "$ADDED_RC"; fi
exit "$THREE_RC"
'''
p.write_text(s[:-len(marker)]+add)
