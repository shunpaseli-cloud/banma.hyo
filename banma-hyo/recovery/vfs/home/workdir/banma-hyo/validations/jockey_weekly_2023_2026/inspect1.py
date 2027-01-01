
import pandas as pd
pd.set_option('display.width', 260); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 300)
c=pd.read_csv('jockey_consecutive_2weeks.csv')
b=c[c.axis.str.startswith('B') & (c.scope!='騎手×週') & c.scope.str.startswith('全体')]
print(b[['axis','scope','category','layer','n_pairs','autocorr_win_rate','autocorr_win_p','autocorr_top3_rate','autocorr_top3_p','rides','win_rate','top3_rate','next_week_win_rate','next_week_top3_rate']].round(4).to_string())
bj=c[(c.axis=='B:騎手モメンタム')&(c.scope.str.startswith('騎手別'))].sort_values('autocorr_win_rate',ascending=False)
print(bj[['jockey','n_pairs','autocorr_win_rate','autocorr_win_p','autocorr_top3_rate','autocorr_top3_p']].round(4).head(8).to_string())
print(bj[['jockey','n_pairs','autocorr_win_rate','autocorr_win_p']].round(4).tail(4).to_string())
cb=pd.read_csv('jockey_horse_combos.csv')
cols=['jockey','horse','rides','wins','win_rate','top3_rate','other_rides','other_win_rate','uplift_win','uplift_top3','fisher_p_win','horse_ran_2026']
for N in (5,10):
    print('GOLD', N); print(cb[cb['rank_golden_N%d'%N].notna()].sort_values('rank_golden_N%d'%N)[cols].head(5).round(3).to_string())
    print('BAD', N); print(cb[cb['rank_bad_N%d'%N].notna()].sort_values('rank_bad_N%d'%N)[cols].head(5).round(3).to_string())
print('combos', len(cb), 'N>=5', (cb.rides>=5).sum(), 'N>=10', (cb.rides>=10).sum())
