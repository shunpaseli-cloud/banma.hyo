import csv
rows=list(csv.DictReader(open('${S}/h_static_settle_test4/settle/ledger.csv')))
print(rows[0].keys())
for r in rows:
    if r.get('system') in ('prod_H_prev_all3','shadow_pre_h_static','shadow_h_static_C'): print(r['system'], r.get('race_id'), r.get('box'))
