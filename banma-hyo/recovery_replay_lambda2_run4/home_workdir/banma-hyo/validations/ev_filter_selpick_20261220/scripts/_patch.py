
q='scripts/01_run.py'; t=open(q).read()
t=t.replace('''    leak[b] = dict(n_candidates''','''    pk = [k for k in out[b]["winners"] if not k.startswith("posthoc")]
    leak[b] = dict(preregistered_winners_identical=all(out[b]["winners"][k] == out_s[b]["winners"][k] for k in pk), n_candidates''')
t=t.replace('''and leak[b]["winners_identical"] for b in "AB")''','''and leak[b]["preregistered_winners_identical"] for b in "AB")
leak["note_posthoc"] = "winners_identical also compares post-hoc winners chosen on the (scrambled) confirmation period, so it is expected to differ; preregistered_winners_identical uses selection-period winners only."''')
open(q,'w').write(t)
