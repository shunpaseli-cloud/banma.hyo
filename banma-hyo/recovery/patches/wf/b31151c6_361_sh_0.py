import pathlib
p=pathlib.Path('ops/prod/settle.py'); s=p.read_text()
anchor="""    else: skipped.append('prod: 保存なし')
    b1p = root / 'b1' / DN / 'races.csv'"""
assert anchor in s and 'shadow_age4flat_h2m_minus' not in s
add="""        # 2027年1月1日 21:40 追加: 影(a) ≥4歳平場 H2M＋専用特徴量の減点のみ（記録だけ）。≥4歳平場のレースだけ差し替え、他の層は本番のまま。
        # shadow_age4flat_static_h＝静的H（ラムダ2）のBOXそのもの、_exp＝拡大型、_roll＝移動窓。比べるのは ≥4歳平場 の行。
        ap4 = root / 'shadow_age4flat_h2m_minus' / DN / 'boxes.csv'
        if ap4.exists():
            A4 = {r['race_id']: r for r in rcsv(ap4)}
            for nm, col in (('shadow_age4flat_static_h', 'static_h_box'), ('shadow_age4flat_h2m_minus_exp', 'box_exp'), ('shadow_age4flat_h2m_minus_roll', 'box_roll')):
                systems[nm] = [(rid, lay, boxset(A4[rid][col]) if rid in A4 and A4[rid].get(col) else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
        else: skipped.append('影(a) ≥4歳平場H2M減点: 保存なし')
"""
s=s.replace(anchor, add+anchor); p.write_text(s); print('ok')
