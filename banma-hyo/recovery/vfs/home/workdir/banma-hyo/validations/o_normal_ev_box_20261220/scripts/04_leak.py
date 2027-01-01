#!/usr/bin/env python3
"""Time-leak check: scramble trifecta payout sets (results) of all races on/after 2025-01-01
within the same layer & period, rebuild candidates, compare boxes for dates < 2025-01-01."""
import pickle, random, subprocess, json, shutil, os
OUT="outputs"
B=pickle.load(open(f"{OUT}/base.pkl","rb"))
rng=random.Random(20261206)
groups={}
for i,r in enumerate(B["races"]):
    if r["date"]>="2025-01-01": groups.setdefault(r["layer"],[]).append(i)
changed=0
for L,ix in groups.items():
    pays=[B["races"][i]["pays"] for i in ix]; perm=pays[:]; rng.shuffle(perm)
    for i,p in zip(ix,perm):
        if p!=B["races"][i]["pays"]: changed+=1
        B["races"][i]["pays"]=p
os.makedirs("/tmp/evbox_leak",exist_ok=True)
pickle.dump(B,open(f"{OUT}/base_scrambled.pkl","wb"))
src=open("scripts/02_candidates.py").read().replace('pickle.load(open(f"{OUT}/base.pkl", "rb"))','pickle.load(open(f"{OUT}/base_scrambled.pkl", "rb"))').replace('open(f"{OUT}/candidates.pkl", "wb")','open(f"{OUT}/candidates_scrambled.pkl", "wb")')
open("/tmp/evbox_leak/02_scrambled.py","w").write(src)
subprocess.run(["python3","/tmp/evbox_leak/02_scrambled.py"],check=True,capture_output=True)
A=pickle.load(open(f"{OUT}/candidates.pkl","rb"))["CAND"]; S=pickle.load(open(f"{OUT}/candidates_scrambled.pkl","rb"))["CAND"]
base=pickle.load(open(f"{OUT}/base.pkl","rb"))["races"]
pre=[r["rid"] for r in base if r["layer"]=="O_normal" and r["date"]<"2025-01-01"]
post=[r["rid"] for r in base if r["layer"]=="O_normal" and r["date"]>="2025-01-01"]
res={}
for c in A:
    res[c]=dict(pre2025_box_changes=sum(A[c][x]!=S[c][x] for x in pre), post2025_box_changes=sum(A[c][x]!=S[c][x] for x in post))
out=dict(scrambled_races_with_changed_payout=changed, pre2025_O_races=len(pre), post2025_O_races=len(post), per_candidate=res,
         all_pre2025_unchanged=all(v["pre2025_box_changes"]==0 for v in res.values()),
         scrambled_post_boxes_changed_total=sum(v["post2025_box_changes"] for v in res.values()))
json.dump(out,open(f"{OUT}/leak_check.json","w"),indent=1)
print(json.dumps(out,indent=1))
os.remove(f"{OUT}/base_scrambled.pkl")
