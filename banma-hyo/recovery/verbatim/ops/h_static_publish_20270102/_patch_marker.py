import pathlib
p=pathlib.Path('/home/workdir/banma-hyo/ops/h_static_publish_20270102/publish.sh'); s=p.read_text()
anchor="# 本番生成の切り替え（1月3日朝から）"
add='''# 夜の精算で、公開したBOXを本番として記録するための印（settle.py が読む。上書きしない）
mkdir -p $ROOT/ops/prod/h_static_published
python3 - "$RUN" "$V" "$VER" <<'EOF'
import json, sys, csv
run, V, ver = sys.argv[1:]
rows = list(csv.DictReader(open(run + '/h_static_boxes_used.csv')))
json.dump(dict(date='2027-01-02', variant=V, version=ver, boxes={r['race_id']: r['box_' + V] for r in rows}), open('/home/workdir/banma-hyo/ops/prod/h_static_published/20270102.json', 'x'), ensure_ascii=False, indent=1)
EOF
'''
assert anchor in s; p.write_text(s.replace(anchor, add+anchor)); print('ok')
