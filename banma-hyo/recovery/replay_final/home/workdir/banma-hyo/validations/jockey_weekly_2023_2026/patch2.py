p='jockey_weekly_analysis.py'
L=open(p).read().split('\n')
start=[i for i,l in enumerate(L) if l.startswith('# 厩舎欠損')][0]
end=[i for i,l in enumerate(L) if l.startswith('summary_trainer_filled = filled')][0]
block=L[start:end+1]
del L[start:end+1]
pos=[i for i,l in enumerate(L) if l.startswith('df["finished"] = df["finish"].notna()')][0]
L[pos:pos]=block
open(p,'w').write('\n'.join(L))
print('moved', start, end, pos)
