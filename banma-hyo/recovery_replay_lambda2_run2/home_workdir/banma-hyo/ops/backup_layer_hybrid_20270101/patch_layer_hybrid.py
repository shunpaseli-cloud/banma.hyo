import pathlib
B = pathlib.Path('/home/workdir/banma-hyo/ops/backup_layer_hybrid_20270101')
p = pathlib.Path('added_shadows_save.py'); s = (B / 'added_shadows_save.py').read_text()
old_sel = "'h2_lam1':['h2_lam1_s050'], 'wtdiff':['age4_wtdiff30_skip']}"
assert s.count(old_sel) == 1
s = s.replace(old_sel, "'h2_lam1':['h2_lam1_s050'], 'wtdiff':['age4_wtdiff30_skip'], 'layer_hybrid':['layer_hybrid_p4']}")
old_k = "kinds = select[a.only] if a.only else ['rain_slow_4box','h2_penalty_s050','h2_penalty_s025','h2_lam1_s050']"
assert s.count(old_k) == 1
s = s.replace(old_k, "kinds = select[a.only] if a.only else ['rain_slow_4box','h2_penalty_s050','h2_penalty_s025','h2_lam1_s050','layer_hybrid_p4']  # 2027年1月1日 layer_hybrid_p4 を追加")
old_c = "choices=['graded','rain','h2','h2_050','h2_025','h2_lam1','wtdiff']"
assert s.count(old_c) == 1
s = s.replace(old_c, "choices=['graded','rain','h2','h2_050','h2_025','h2_lam1','wtdiff','layer_hybrid']")
old_b = "                if k in ('h2_penalty_s050','h2_penalty_s025','h2_lam1_s050'):"
assert s.count(old_b) == 1
s = s.replace(old_b, "                if k == 'layer_hybrid_p4':\n                    from layer_hybrid_shadow import save_layer_hybrid\n                    out[k] = save_layer_hybrid(c)\n                elif k in ('h2_penalty_s050','h2_penalty_s025','h2_lam1_s050'):")
s = s.replace("[--only graded|rain|h2|h2_050|h2_025|h2_lam1|wtdiff]", "[--only graded|rain|h2|h2_050|h2_025|h2_lam1|wtdiff|layer_hybrid]")
p.write_text(s)

p = pathlib.Path('added_shadows_settle.py'); s = (B / 'added_shadows_settle.py').read_text()
o = "         'h2_lam1_s050':'shadow_h2_lam1_s050',\n"
assert s.count(o) == 1
s = s.replace(o, o + "         'layer_hybrid_p4':'shadow_layer_hybrid_p4',\n")
o = "if k in H2KINDS or k=='age4_wtdiff30_skip':"
assert s.count(o) == 1
s = s.replace(o, "if k in H2KINDS or k in ('age4_wtdiff30_skip','layer_hybrid_p4'):")
o = "        elif kind=='age4_wtdiff30_skip':"
assert s.count(o) == 1
s = s.replace(o, "        elif kind=='layer_hybrid_p4':\n            if len(b)!=3 or st!=600: raise ValueError(f'{rid}: layer_hybrid_p4は3頭BOX600円のみ')\n            row.update(source=r['source'],p4_box=r['p4_box'],changed=r['changed'])\n" + o)
p.write_text(s)
print('patched')
