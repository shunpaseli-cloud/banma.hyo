exec(open('work/probe_slope.py').read().split("print('----')")[0].replace("print(K,mode","pass #"))
for K in (3,4,5,6):
  for wt in ('lin','eq'):
    a=[]
    for h in H:
        x=np.array(h[:K],float)
        if len(x)<K or not np.isfinite(x).all(): a.append(np.nan); continue
        xc=x[::-1]  # chronological
        t=np.arange(K)
        if wt=='lin':
            w=np.arange(1,K+1,dtype=float)
        else: w=np.ones(K)
        tm=np.average(t,weights=w); xm=np.average(xc,weights=w)
        a.append(np.sum(w*(t-tm)*(xc-xm))/np.sum(w*(t-tm)**2))
    a=np.array(a); ok=np.isfinite(a)&np.isfinite(b)
    print(K,wt,round(np.isclose(a[ok],b[ok],atol=1e-6).mean(),4), round(np.corrcoef(a[ok],b[ok])[0,1],4))
