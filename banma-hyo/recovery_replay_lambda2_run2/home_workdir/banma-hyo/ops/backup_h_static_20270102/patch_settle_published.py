import pathlib
p=pathlib.Path('/home/workdir/banma-hyo/ops/prod/settle.py'); s=p.read_text()
anchor="""        # 2027年1月1日 21:40 追加: 影(a)"""
assert anchor in s and 'h_static_published' not in s
add="""        # 2027年1月1日 22:10 追加: 公開版を静的H（B/C）に差し替えた日は、公開したBOX（ops/prod/h_static_published/<YYYYMMDD>.json）を本番として精算し、
        # 差し替え前の本番を shadow_pre_h_static として残す（朝の生成時点では enabled=false だった日でも公開どおりに精算するため）。
        pub = ROOT / 'ops/prod/h_static_published' / f'{DN}.json'
        if pub.exists():
            PB = json.load(open(pub))['boxes']
            if 'shadow_pre_h_static' not in systems: systems['shadow_pre_h_static'] = [(rid, lay, bx) for rid, lay, bx in systems['prod_H_prev_all3']]
            systems['prod_H_prev_all3'] = [(rid, lay, boxset(PB[rid]) if PB.get(rid) else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
"""
s=s.replace(anchor, add+anchor); p.write_text(s); print('ok')
