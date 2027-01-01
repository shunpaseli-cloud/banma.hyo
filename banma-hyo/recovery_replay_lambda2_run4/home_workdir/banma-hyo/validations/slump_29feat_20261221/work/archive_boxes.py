# Read-only: compare archived prediction snapshots' boxes with current published saved boxes.
import json, os, re, pandas as pd
F='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/public/'
def races(p):
    x=json.load(open(p)); rs=x['races'] if isinstance(x,dict) else x
    if isinstance(rs,dict): rs=list(rs.values())
    return rs
def box(r):
    sm=r.get('selection_meta') or {}
    bh=sm.get('box_horses')
    if bh:
        try: return '-'.join(sorted((re.match(r'(\d+)',s).group(1) for s in bh),key=int))
        except Exception: pass
    t=r.get('tickets')
    if t:
        s=sorted(set(int(v) for c in t for v in c)); return '-'.join(map(str,s))
    return None
cur={r['race_id']:box(r) for r in races(F+'confidence-results.json')}
rows=[]
for d in sorted(os.listdir(F+'prediction-history')):
    p=F+'prediction-history/'+d+'/confidence-results.json'
    if not os.path.exists(p): continue
    try: rs=races(p)
    except Exception as e: print(d,e); continue
    for r in rs:
        rid=r.get('race_id'); 
        if not rid: continue
        rows.append(dict(archive=d,rid=rid,date=r.get('race_date'),box_arch=box(r),timing=r.get('snapshot_timing'),saved=r.get('snapshot_saved_at'),rec=r.get('recommended'),box_cur=cur.get(rid)))
df=pd.DataFrame(rows)
df.to_csv('work/archive_boxes.csv',index=False)
print(df.groupby('archive').agg(n=('rid','count'),dmin=('date','min'),dmax=('date','max')).to_string())
# per race: earliest archive
df['same']=df.box_arch==df.box_cur
print(df.groupby(['archive','date']).agg(n=('rid','count'),same_as_current=('same','sum')).to_string())
