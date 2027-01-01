import csv,glob
rows=list(csv.DictReader(open(glob.glob('/home/workdir/banma-hyo/shadow_records/_dryrun/three_way_20270101/full/daily_20261230/run_*/cumulative_races.csv')[0])))
print('changed',sum(r['prod_box']!=r['shadow_box'] for r in rows))
