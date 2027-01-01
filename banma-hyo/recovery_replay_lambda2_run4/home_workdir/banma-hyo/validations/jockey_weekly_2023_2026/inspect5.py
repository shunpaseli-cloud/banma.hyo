
import pandas as pd
pd.set_option('display.width', 300); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 300)
S=pd.read_csv('jockey_losing_streak_rebound.csv')
print(S[S.section=='全体条件比較'][['streak_type','rides','wins','win_rate','top3_rate','other_win_rate','other_top3_rate','binom_p_win_vs_other']].round(4).to_string())
s=pd.read_csv('jockey_weekly_summary.csv')
o=s[s.row_type=='全期間ランキング']
print('win rate top'); print(o[o.rides>=500].sort_values('win_rate',ascending=False)[['jockey','rides','wins','win_rate','top3_rate','mean_rank_gap']].head(5).round(4).to_string())
print('gap'); print(o[o.rides>=500].sort_values('mean_rank_gap',ascending=False)[['jockey','rides','win_rate','mean_pred_rank','mean_rank_gap']].round(4).to_string())
c=s[(s.row_type=='直近vs以前の変化')&(s.rides_recent>=50)].sort_values('win_rate_change')
print(c[['jockey','rides_recent','win_rate_recent','win_rate_before','win_rate_change','top3_rate_recent','top3_rate_before','top3_rate_change','mean_rank_gap_recent']].round(4).to_string())
ol=s[s.row_type=='全期間×層']
for L in ['≤3歳','≥4歳平場','重賞']:
    x=ol[(ol.layer==L)&(ol.rides>= (20 if L=='重賞' else 200))].sort_values('win_rate',ascending=False)
    print(L); print(x[['jockey','rides','win_rate','top3_rate','mean_rank_gap']].head(3).round(4).to_string())
w=s[(s.row_type=='週次')&(s.week_start>='2026-10-01')]
print(w.groupby('week_start').agg(rides=('rides','sum'),wins=('wins','sum')).assign(wr=lambda d:d.wins/d.rides).round(4))
df=pd.read_csv('horse_rides_dataset.csv', usecols=['race_id','date','win','layer','jockey'])
print('overall win rate', df.win.mean())
