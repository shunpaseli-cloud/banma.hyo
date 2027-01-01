import pandas as pd
F=pd.read_pickle('/home/workdir/banma-hyo/validations/age4flat_specific_features_20270101/_features_age4flat.pkl')
F=F[F.layer=='≥4歳平場'].copy(); F['m']=F.rid.str[:6]
c=F.groupby('m')[['class_up','class_drop','class_width','same_class_margin','moist_apt','fin_std','prev_bw_change','sled_diff']].apply(lambda g:g.notna().mean().round(2))
print(c.tail(10).to_string())
print(F.class_up.value_counts().head(), F.class_drop.value_counts().head())
