import pathlib
p=pathlib.Path('ops/run_prod_prediction_save.sh'); s=p.read_text()
i=s.index('# 2027年1月1日 16:10 ユーザー決定')
block=s[i:s.rindex('exit $RC')]
s=s[:i]+'exit $RC\n'
j=s.index('# 2027年1月1日追加:')
s=s[:j]+block+s[j:]
p.write_text(s)
