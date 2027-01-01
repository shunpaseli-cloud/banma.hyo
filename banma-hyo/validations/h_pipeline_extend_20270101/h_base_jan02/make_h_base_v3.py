#!/usr/bin/env python3
# 1月2日 全12R（≥4歳平場＝確定済み、≤3歳＝v2基準として固定した作り直し版、R08＝重賞・対象外）。既存ファイルは読むだけ。
import pandas as pd, shutil, os
H='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/h_base_jan02'
s=open('/workspace/banma-hyo/t211_transcript.txt',encoding='utf-8',errors='replace').read()
print('transcript snippet:', s[930900:931500].replace('\\n','\n'))
y=pd.read_csv(f'{H}/y_rebuild/h_prev_y_20270102_UNVERIFIED.csv')
ver=f'{H}/y_rebuild/h_prev_y_20270102_verified.csv'
assert not os.path.exists(ver); y.to_csv(ver,index=False)
old=pd.read_csv(f'{H}/h_base_scores_20270102.csv',encoding='utf-8-sig')
a4=pd.read_csv(f'{H}/h_base_scores_20270102_age4flat_only.csv',encoding='utf-8-sig')
nm={(r.race_id,int(r.umaban)):r.馬名 for r in old.itertuples()}
print('old layers', old.groupby('race_id').層.first().to_dict())
yy=pd.DataFrame(dict(race_id=y.rid,umaban=y.umaban.astype(int),馬名=[nm.get((r,int(u)),'') for r,u in zip(y.rid,y.umaban)],層='≤3歳',score=y.score.round(6),rank=y['rank'].astype(int)))
assert (yy.馬名!='').all()
g=old[old.race_id=='20270102-R08'].copy(); g['層']='重賞・対象外'; g['score']=''; g['rank']=''
out=pd.concat([a4,yy,g[['race_id','umaban','馬名','層','score','rank']]]).sort_values(['race_id','umaban'])
p=f'{H}/h_base_scores_20270102_v3.csv'; assert not os.path.exists(p); out.to_csv(p,index=False,encoding='utf-8-sig')
print('rows',len(out),'races',out.race_id.nunique(), out.groupby('race_id').層.first().to_dict())
for rid,d in out[out.層!='重賞・対象外'].groupby('race_id'):
    d=d.copy(); d['rank']=d['rank'].astype(int); print(rid, '-'.join(map(str,sorted(d[d['rank']<=3].umaban))))
print('lowj rows', y[y.lowj].to_dict('records'))
