
import os, pickle, sys
import numpy as np
roots=['/workspace','/cursor/stores','/home/box/.cache','/tmp']
seen=set()
for root in roots:
  for dp, dn, fn in os.walk(root):
    dn[:] = [d for d in dn if d not in ('node_modules','site-packages','venv','.git')]
    for f in fn:
      p=os.path.join(dp,f)
      if not (f.endswith('.pkl') or f.endswith('.pickle') or f.endswith('.npz') or f.endswith('.pkl.gz')): continue
      rp=os.path.realpath(p)
      try: sz=os.path.getsize(p)
      except: continue
      info=''
      try:
        if f.endswith('.npz'):
          z=np.load(p, allow_pickle=True); info='npz keys='+','.join(z.files[:15])
        else:
          import pandas as pd
          o=pd.read_pickle(p)
          if hasattr(o,'columns'):
            cols=list(map(str,o.columns))
            info=f'DF {o.shape} cols='+','.join(cols[:12])+(' ...' if len(cols)>12 else '')
            flags=[c for c in ['bw_today','abs_other_top3_sh','past_form','in_box','moist_prev_race_same_day','horse_key','lowj','mem'] if c in cols]
            info+=' FLAGS='+','.join(flags)
          elif isinstance(o, dict):
            info='dict keys='+','.join(map(str,list(o.keys())[:15]))
          else:
            info=type(o).__name__
      except Exception as e:
        info='ERR '+type(e).__name__+': '+str(e)[:80]
      print(sz, p, '|', info)
