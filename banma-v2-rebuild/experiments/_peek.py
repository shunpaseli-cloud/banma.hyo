import pandas as pd, pickle
B='/home/workdir/banma-hyo/validations/'
files={
 'race_csv':B+'one_hit_vs_zero_hit_20261228/_baseline_race.csv',
 'horse_csv':B+'one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv',
 'race_feat':B+'miss_deep_dive_20261228/_race_features.pkl',
 'horses':B+'miss_deep_dive_20261228/_horses.pkl',
 'starts':B+'jockey_and_sled_affinity_20261228/_starts_features.pkl',
 'zb':B+'zero_base_raw_features_20261228/_zb_horses.pkl',
}
pd.set_option('display.width',250); pd.set_option('display.max_columns',400)
for k,f in files.items():
    o = pd.read_csv(f) if f.endswith('.csv') else pd.read_pickle(f)
    print('=====',k,type(o))
    if isinstance(o,dict):
        print('dict keys', list(o.keys())[:30]); continue
    print(o.shape)
    for c in o.columns:
        s=o[c]
        ex = s.dropna().iloc[0] if s.notna().any() else None
        print(f'  {c!s:40s} {str(s.dtype):16s} na={s.isna().mean():.3f} nun={s.nunique()} ex={str(ex)[:60]}')
