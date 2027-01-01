import csv
L='/home/workdir/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2'
rows=[r for r in csv.DictReader(open(L+'/age4flat_scores_20270102_20270103_provisional.csv',encoding='utf-8-sig')) if r['日付']=='2027-01-02' and not r['暫定'].strip()]
add=[r for r in csv.DictReader(open(L+'/age4flat_scores_20270102_20270103_R12_addendum.csv',encoding='utf-8-sig')) if r['日付']=='2027-01-02' and not r['暫定'].strip()]
cols=['日付','レース','馬','スコア','順位','BOXの3頭','O_H50基礎','class_up','水分_前日帯yhat','補正重み','暫定']
with open('/home/workdir/banma-hyo/shadow_records/_dryrun/h_static_0102_v3_inputs/age4flat_scores_20270102_with_R12.csv','x',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore'); w.writeheader(); w.writerows(rows+add)
print(len(rows),len(add),sorted({r['レース'] for r in rows+add}))
