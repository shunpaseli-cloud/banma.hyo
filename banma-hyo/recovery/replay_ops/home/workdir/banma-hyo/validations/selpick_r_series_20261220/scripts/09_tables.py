import json
E=json.load(open("outputs/eval_results.json")); S=json.load(open("outputs/selection.json"))
def f(x,n=2): return f"{x:.{n}f}"
def ci(c): return f"[{c[0]:.1f}, {c[1]:.1f}]" if c else "—"
lines=[]
for key,bn in (("S2on","土台A: SEL_PICK（S2あり）"),("S2off","土台B: SEL_PICK S2なし（完全point-in-time）")):
    models=[("base+O_base","基準")]
    for ax,nm in (("comp","合成最大"),("roi","ROI最大"),("hits","的中最大")):
        for kind in ("combo","overall_best"):
            m=S["winners"][key][ax][kind]
            if m not in [x[0] for x in models]: models.append((m,f"事前登録・{nm}勝者"+("（コンボ）" if kind=="combo" else "（全体最良）")))
            else:
                for i,(mm,t) in enumerate(models):
                    if mm==m and t!="基準" and nm not in t: models[i]=(mm,t+f"＝{nm}勝者")
    for m in ["R_Y_logpay_a0.25+O_base","R_Y_logpay_a0.5+O_base","R_Y_logpay_a1.0+O_base","R_Y_sqrtpay+O_base","R_Y_linpay+O_base","R_Y_upset2+O_base","R_Y_upset2_m1.5+O_base","R_Y_paytarget+O_base","base+R_O_logpay_a0.25","base+R_O_logpay_a0.5","base+R_O_logpay_a1.0","base+R_O_sqrtpay","base+R_O_upset2","base+R_O_upset2_m1.5"]:
        if m not in [x[0] for x in models]: models.append((m,"候補（単独側）"))
    ph=E["posthoc_reference"][key]["max_composite"]
    lines.append(f"\n### {bn}\n")
    lines.append("| 区分 | モデル | 選定 的中/ROI/合成 | 確認 ≤3歳 | 確認 ≥4歳平場 | 確認 重賞 | 確認 合計的中 | 的中率 | ROI | top1除外ROI | top3除外ROI | 合成 | 対基準 的中差 [95%CI] | 対基準 ROI差pt [95%CI] | 直近11/08〜12/14 的中/ROI/合成 | 不調11/21〜12/14 的中/ROI/合成 |")
    lines.append("|"+"---|"*18)
    for m,t in models:
        v=E["results"][key][m]; s=v["selection"]["ALL"]; c=v["confirmation"]; a=c["ALL"]; r1=v["recent_1108_1214"]["ALL"]; r2=v["recent_1121_1214"]["ALL"]
        bs=c.get("bootstrap_vs_base")
        tt = t + ("（事後最良）" if m==ph and t!="基準" else "")
        lay=lambda L: f"{c[L]['hits']}/{c[L]['races']}・{f(c[L]['roi_pct'])}%"
        lines.append(f"| {tt} | " + chr(96) + m + chr(96) + f" | {s['hits']} / {f(s['roi'])}% / {f(s['comp'],3)} | {lay('Y')} | {lay('O_normal')} | {lay('O_graded')} | **{a['hits']}** | {f(a['hit_rate_pct'])}% | {f(a['roi_pct'])}% | {f(a['roi_excl_top1_pct'])}% | {f(a['roi_excl_top3_pct'])}% | {f(a['composite'],3)} | " + (f"{bs['diff_hits']} {ci(bs['diff_hits_ci95'])} | {f(bs['diff_roi_pt'])} {ci(bs['diff_roi_ci95'])}" if bs else "— | —") + f" | {r1['hits']}/{r1['races']} / {f(r1['roi_pct'])}% / {f(r1['composite'],3)} | {r2['hits']}/{r2['races']} / {f(r2['roi_pct'])}% / {f(r2['composite'],3)} |")
open("outputs/tables.md","w").write("\n".join(lines))
print("\n".join(lines))
for key in ("S2on","S2off"):
  for m in ("base+O_base","R_Y_linpay+O_base","R_Y_sqrtpay+O_base","base+R_O_sqrtpay","R_Y_sqrtpay+R_O_sqrtpay"):
      for w in ("recent_1108_1214","recent_1121_1214"):
        x=E["results"][key][m][w]; print(key,m,w,[(x[L]['hits'],x[L]['races'],x[L]['roi_pct']) for L in ('Y','O_normal','O_graded')], x['ALL']['roi_excl_top1_pct'], x['ALL']['roi_excl_top3_pct'])
