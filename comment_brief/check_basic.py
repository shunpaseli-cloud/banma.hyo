import json,re
a=json.load(open("/workspace/comment_brief/v2_draft_a.json")); b=json.load(open("/workspace/comment_brief/v2_draft_b.json"))
v2={**a,**b}
json.dump(v2, open("/workspace/comment_brief/v2_draft.json","w"), ensure_ascii=False, indent=1)
pack=json.load(open("/home/workdir/banma-hyo/ops/comments/packs/20270102/material_pack.json"))
for r in pack["races"]:
    t=v2[r["race_id"]]
    issues=[]
    for w in ["オッズ","人気","馬体重","自信度0"]:
        if w in t: issues.append("禁止語:"+w)
    if re.search(r"\d+/\d+", t): issues.append("数字日付")
    if re.search(r"0\.\d{2,}", t): issues.append("小数")
    if "\n" in t: issues.append("改行")
    print(r["race_id"], len(t), issues)
