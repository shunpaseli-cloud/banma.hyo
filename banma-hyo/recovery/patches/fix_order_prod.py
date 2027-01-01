import pathlib
p=pathlib.Path('/home/workdir/banma-hyo/ops/run_prod_prediction_save.sh'); s=p.read_text()
i=s.index('# 2027年1月1日 16:10 ユーザー決定')
j=s.index('# 2027年1月1日追加: 重賞自信度フィルタ')
block=s[i:j]
k=s.index('# 2027年1月1日 19:37 ユーザー承認')
assert k<i
s=s[:i]+s[j:]
s=s[:k]+block+s[k:]
p.write_text(s); print('moved', len(block))
