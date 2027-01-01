import pathlib
p=pathlib.Path('ops/prod/settle.py'); s=p.read_text()
old="""        systems['prod_H_prev_all3'] = [(r['race_id'], r['layer'], boxset(r['box'])) for r in P]
"""
new="""        systems['prod_H_prev_all3'] = [(r['race_id'], r['layer'], boxset(r['box'])) for r in P]
        # 2027年1月1日 16:10 ユーザー決定「重賞は再建のを使おう」: 本番は差し替え後のBOX（graded_p4_boxes.csv の box）で精算し、
        # 差し替え前の本番は prod_orig として別に精算する。差し替え記録が無い日（変更前の保存）は本番＝差し替え前。
        systems['prod_orig'] = [(r['race_id'], r['layer'], boxset(r['box'])) for r in P]
        gp = root / 'prod' / DN / 'graded_p4_boxes.csv'
        if gp.exists():
            G = {r['race_id']: r for r in rcsv(gp)}
            systems['prod_H_prev_all3'] = [(r['race_id'], r['layer'], boxset(G[r['race_id']]['box']) if r['race_id'] in G and G[r['race_id']].get('box') else boxset(r['box'])) for r in P]
        else: skipped.append('重賞P4差し替え: graded_p4_boxes.csv なし（本番は差し替え前のBOXで精算）')
"""
assert s.count(old)==1
s=s.replace(old,new)
p.write_text(s)
