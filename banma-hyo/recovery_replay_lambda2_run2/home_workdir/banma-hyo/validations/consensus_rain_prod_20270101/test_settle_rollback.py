
import json, csv, pathlib, subprocess, shutil, sys
B=pathlib.Path('/home/workdir/banma-hyo'); T=B/'shadow_records/_dryrun/consensus_rain_20270101/settle_test'
T.mkdir(parents=True, exist_ok=False)
cfg=json.loads((B/'ops/prod/consensus_rain_prod.json').read_text()); cfg['start_date']='2027-01-02'
(T/'cfg.json').write_text(json.dumps(cfg,ensure_ascii=False))
def day(D, n, lay, new_hits):
    DN=D.replace('-',''); d=T/'prod'/DN; d.mkdir(parents=True)
    rows=[]; races=[]
    for i in range(1,n+1):
        rid=f'{DN}-R{i:02d}'
        rows.append({'date':D,'race_id':rid,'race_no':i,'post_time':'12:00','race_name':'','layer_prod':lay,'layer':lay,'moisture_pct':2.5,'rain_band':1,'cur_box':'1-2-3','cur_box_source':'prod','r1_box':'4-5-6','r1_order':'4-5-6','box':'4-5-6','box_source':'consensus_r1','changed':1,'reason':'','r1_detail':''})
        win = [4,5,6] if new_hits else [1,2,3]
        races.append({'race_no':i,'status':'確定','三連単':[{'組合せ':'-'.join(map(str,win)),'払戻円':5000}],'top3':[{'馬番':x} for x in win]})
    with open(d/'consensus_rain_boxes.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    (T/f'res_{DN}.json').write_text(json.dumps({'races':races},ensure_ascii=False))
    p=subprocess.run([sys.executable,str(B/'ops/prod/consensus_rain_settle.py'),'--date',D,'--root',str(T),'--results',str(T/f'res_{DN}.json'),'--config',str(T/'cfg.json')],capture_output=True,text=True)
    print(D, p.stdout.strip()[:600], p.stderr[-400:])
day('2027-01-02',6,'≤3歳',False)   # 6 changed: not ready
day('2027-01-03',6,'≤3歳',False)   # 12 changed: trigger
print(json.loads((T/'cfg.json').read_text())['enabled'], json.loads((T/'cfg.json').read_text())['disabled_layers'])
day('2027-01-03',6,'≤3歳',False)   # rerun: no duplicate append
