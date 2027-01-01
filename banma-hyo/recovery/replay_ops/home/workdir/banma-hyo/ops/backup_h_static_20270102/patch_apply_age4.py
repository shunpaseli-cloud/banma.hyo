p='/home/workdir/banma-hyo/ops/prod/h_static_apply.py'
s=open(p).read()
s=s.replace("def compute(D, prod_dir, h_dir, cfg, share_file, graded_csv=None, consensus_csv=None):",
"""def load_age4(D, h_dir, age4_csv=None):
    \"\"\"≥4歳平場の静的H（ラムダ2: O_H50＋class_up、11月モデル凍結、age4_pl のBOX）。暫定の行は使わない。\"\"\"
    cands = [pathlib.Path(age4_csv)] if age4_csv else [h_dir / 'age4flat_scores.csv', ROOT / 'validations/h_pipeline_extend_20270101/age4flat_lambda2/age4flat_scores_20270102_20270103_provisional.csv']
    for p in cands:
        if not p.is_file(): continue
        out = {}
        for q in CR.rcsv(p):
            if q.get('日付') != D or (q.get('暫定') or '').strip(): continue
            out.setdefault(q['レース'], {})[int(q['馬'])] = (int(float(q['順位'])), q['BOXの3頭'])
        if out: return out, str(p)
    return {}, ''

def compute(D, prod_dir, h_dir, cfg, share_file, graded_csv=None, consensus_csv=None, age4_csv=None):""")
s=s.replace("    out = []\n    for r in races:\n        rid = r['race_id']; hs = HS.get(rid, [])\n        g = G.get(rid); c = C.get(rid)",
"    A4, a4src = load_age4(D, h_dir, age4_csv)\n    out = []\n    for r in races:\n        rid = r['race_id']; hs = HS.get(rid, [])\n        g = G.get(rid); c = C.get(rid)")
old="""            else:
                h_rank = dict(p_rank); rec['h_source'] = 'prod_code_substitute'"""
new="""            elif rid in A4:
                h_rank = {u: v[0] for u, v in A4[rid].items()}; rec['h_source'] = 'h_static_age4_lambda2_frozen_nov'
                h_box_override = set(CR.boxl(next(iter(A4[rid].values()))[1]))
            else:
                h_rank = dict(p_rank); rec['h_source'] = 'prod_code_substitute'"""
assert old in s; s=s.replace(old,new)
old="""                h_order = sorted(h_rank, key=lambda u: (h_rank[u], u)); h_box = set(h_order[:3])"""
new="""                h_order = sorted(h_rank, key=lambda u: (h_rank[u], u)); h_box = set(h_order[:3])
                if rec['h_source'] == 'h_static_age4_lambda2_frozen_nov' and len(h_box_override) == 3:
                    h_box = h_box_override; h_order = sorted(h_box, key=lambda u: (h_rank[u], u)) + [u for u in h_order if u not in h_box]"""
assert old in s; s=s.replace(old,new)
s=s.replace("ap.add_argument('--consensus-csv')","ap.add_argument('--consensus-csv'); ap.add_argument('--age4-csv')")
s=s.replace("rows, share_ok = compute(D, prod, h_dir, cfg, share, a.graded_csv, a.consensus_csv)","rows, share_ok = compute(D, prod, h_dir, cfg, share, a.graded_csv, a.consensus_csv, a.age4_csv)")
s=s.replace("- H順位: ≤3歳は ops/h_daily/out/<DN>/h_horse_scores.csv の h_rank（静的H、メムロボブサップは先頭固定）。≥4歳平場は本番アプリの順位で代用（静的H版が届いたら差し替え）。",
"- H順位: ≤3歳は ops/h_daily/out/<DN>/h_horse_scores.csv の h_rank（静的H、メムロボブサップは先頭固定）。≥4歳平場はラムダ2の静的H（age4flat_scores.csv、BOXは age4_pl の3頭）。その日の確定版が無いときだけ本番アプリの順位で代用（h_source=prod_code_substitute）。")
open(p,'w').write(s); print('ok')
