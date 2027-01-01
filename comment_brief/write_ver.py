from pathlib import Path
base = Path("/home/workdir/banma-hyo/validations/comment_brief_20270101/")
txt = Path("/workspace/comment_brief/verification_base.md").read_text()
old1 = "対象: `editorial_comments_20270102_v2.json`（初稿は `editorial_comments_20270102_v2_draft1.json` として保存）"
print("found1", old1 in txt)
txt = txt.replace(old1, "対象: `editorial_comments_20270102_v2_fixed.json`（照合済みの最終試作）。`editorial_comments_20270102_v2.json` は5Rの修正途中の版で、「その後も5着・7着・4着」と時系列の向きが逆になっている。初稿は `editorial_comments_20270102_v2_draft1.json`。上書き禁止のため、修正版は別名で保存した。")
old2 = "近5走で一番良かったのが10月25日の3着だ」 |"
print("found2", old2 in txt)
txt = txt.replace(old2, "近5走で一番良かったのが10月25日の3着だ」（途中版の v2.json では「その後も」になっていたので、fixed で直した） |")
txt += "\n## 付録: 初稿からの抜き出し（機械照合）\n\n```\n" + Path("/workspace/comment_brief/verify_draft1.txt").read_text() + "\n```\n"
with open(base/"verification.md","x") as f:
    f.write(txt)
print("written")
