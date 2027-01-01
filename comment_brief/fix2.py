import json
base="/home/workdir/banma-hyo/validations/comment_brief_20270101/"
v2=json.load(open(base+"editorial_comments_20270102_v2.json"))
a="前走12月20日は6着で、その後も5着・7着・4着。"
assert a in v2["20270102-R05"]
v2["20270102-R05"]=v2["20270102-R05"].replace(a,"前走12月20日は6着で、その前も5着・7着・4着。")
with open(base+"editorial_comments_20270102_v2_fixed.json","x") as f:
    json.dump(v2,f,ensure_ascii=False,indent=1)
    f.write("\n")
print(len(v2["20270102-R05"]))
