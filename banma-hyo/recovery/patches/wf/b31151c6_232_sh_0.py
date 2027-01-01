import csv
src='/home/workdir/banma-hyo/shadow_records/_dryrun/h_static_0102_v2/h_static_prod/20270102/h_static_boxes.csv'
rows=list(csv.DictReader(open(src)))
# 試験1: enabled=true, variant=C と同じ状態（box を C に）
for r in rows: r['box']=r['box_C']; r['box_source']='h_static_C:'+r['src_C']
w=csv.DictWriter(open('/home/workdir/banma-hyo/shadow_records/_dryrun/h_static_settle_test/prod/20270102/h_static_boxes.csv','x'),fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
