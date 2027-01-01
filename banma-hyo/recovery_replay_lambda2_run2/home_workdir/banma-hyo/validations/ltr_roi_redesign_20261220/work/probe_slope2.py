exec(open('work/probe_slope.py').read().split("print('----')")[0].replace("print(K,mode","pass #"))
a=np.array([0.8*(h[0]-np.mean(h[1:5])) if len(h)>=5 and np.isfinite(h[:5]).all() else np.nan for h in H])
bad=np.where(~(np.isclose(np.nan_to_num(a,nan=-9),np.nan_to_num(b,nan=-9))))[0]
print(len(bad), 'nan a',np.isnan(a).sum(),'nan b',np.isnan(b).sum())
for i in bad[:15]:
    print(F.iloc[i].rid, F.iloc[i].umaban, b[i], a[i], [round(x,4) for x in H[i]], F.iloc[i].horse_starts)
for K in (2,3,4):
    a2=np.array([0.8*(h[0]-np.mean(h[1:K])) if 2<=len(h)<5 and len(h)>=K and np.isfinite(h[:K]).all() else np.nan for h in H])
