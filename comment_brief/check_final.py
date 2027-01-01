import json,re
v2=json.load(open("/home/workdir/banma-hyo/validations/comment_brief_20270101/editorial_comments_20270102_v2.json"))
d1=json.load(open("/home/workdir/banma-hyo/validations/comment_brief_20270101/editorial_comments_20270102_v2_draft1.json"))
print("changed:", [k for k in v2 if v2[k]!=d1[k]])
for k,t in v2.items():
    bad=[w for w in ["オッズ","人気","馬体重"] if w in t]
    if re.search(r"\d+/\d+",t) or re.search(r"0\.\d{2,}",t) or "\n" in t: bad.append("形式")
    print(k,len(t),bad)
print(v2["20270102-R05"]); print(v2["20270102-R10"])
