from pathlib import Path
p=Path('/home/workdir/banma-hyo/ops/prod/three_way_settle.py')
s=p.read_text()
add=Path('/home/workdir/banma-hyo/shadow_records/_dryrun/three_way_age4_addition_20270101.py.txt').read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
rep('def refuse_symlink(p):',add+'def refuse_symlink(p):')
header="    md = [f'# 3系統比較 {jp(D)}', '', f'累積期間:"
idx=s.index(header)
end=s.index('\n',idx)
s=s[:end]+"\n    md += age4_markdown(D, start, age4)"+s[end:]
rep('def markdown(D, start, days, daily, cum, history, notes):','def markdown(D, start, days, daily, cum, history, notes, age4=None, reference=None):')
rep("    if notes: md += ['## 注意', ''] + [f'- {n}' for n in notes] + ['']\n    return",
    "    if notes: md += ['## 注意', ''] + [f'- {n}' for n in notes] + ['']\n    if reference is not None: md += reference_markdown(reference)\n    else: md += ['## 過去の参考成績（固定）', '', '保存済みの参考表を読み込めませんでした。', '']\n    return")
rep("    a = ap.parse_args()\n    D = norm(a.date)",
    "    ap.add_argument('--create-reference', action='store_true', help='固定の過去参考表を初回のみ作成')\n    a = ap.parse_args()\n    if a.create_reference: return create_reference()\n    D = norm(a.date)")
rep("ap.add_argument('--date', required=True)","ap.add_argument('--date')")
rep("        for k in ['", "        for k in ['") if False else None
rep("        cum = summarize('cumulative', allrows)",
"""        cum = summarize('cumulative', allrows)
        age4 = age4_summary(run, days)
        reference = None
        try:
            reference = rcsv(REFERENCE)
            run.track(REFERENCE)
            if not reference or any(k not in reference[0] for k in REFCOLS):
                raise ValueError('参考表の列が不正')
        except Exception as e:
            reference = None
            run.errors.append(f'過去の参考成績 {REFERENCE}: {e}')""")
rep("'comparison.md': markdown(D, start, days, daily, cum, history, notes),",
    "'age4_cumulative.csv': csvtext(AGE4COLS, age4),\n            'comparison.md': markdown(D, start, days, daily, cum, history, notes, age4, reference),")
p.write_text(s)
