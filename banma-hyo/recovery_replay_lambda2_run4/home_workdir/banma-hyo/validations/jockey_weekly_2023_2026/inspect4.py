
import pandas as pd
pd.set_option('display.width', 300); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 300)
S=pd.read_csv('jockey_losing_streak_rebound.csv')
a=S[S.section.isin(['全体','全体条件比較'])]
print(a[['section','streak_type','bucket','rides','wins','win_rate','top3_rate','model_low_rides','model_low_win_rate','upset_win_share_of_rides','other_win_rate','other_top3_rate','binom_p_win_vs_other']].round(4).to_string())
a=S[S.section.isin(['全体条件比較×層'])]
print(a[['streak_type','layer','rides','win_rate','top3_rate','other_win_rate','binom_p_win_vs_other']].round(4).to_string())
a=S[(S.section=='全体×層')]
print(a[['streak_type','bucket','layer','rides','win_rate','top3_rate']].round(4).to_string())
J=S[S.section=='騎手別']
for c in ['10連敗以上','20連敗以上','2週連続以上未勝利後']:
    s=J[(J.streak_type==c)&(J.rides>=30)].sort_values('win_rate_diff_vs_other',ascending=False)
    print('==',c, 'n jockeys', len(s), 'p<0.05', (s.binom_p_win_vs_other<0.05).sum(), 'q<0.10', (s.bh_q_win_vs_other<0.10).sum(), 'top3 p<0.05', (s.binom_p_top3_vs_other<0.05).sum())
    print(s[['jockey','rides','wins','win_rate','top3_rate','other_win_rate','other_top3_rate','win_rate_diff_vs_other','binom_p_win_vs_other','bh_q_win_vs_other','binom_p_top3_vs_other','bh_q_top3_vs_other']].round(4).head(8).to_string())
    print(s[['jockey','rides','wins','win_rate','other_win_rate','win_rate_diff_vs_other','binom_p_win_vs_other','bh_q_win_vs_other']].round(4).tail(4).to_string())
