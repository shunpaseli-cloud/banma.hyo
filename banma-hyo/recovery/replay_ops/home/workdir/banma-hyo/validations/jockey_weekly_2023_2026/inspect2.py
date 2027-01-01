
import pandas as pd
pd.set_option('display.width', 260); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 300)
H=pd.read_csv('jockey_h2h_matrix.csv')
print('pairs', len(H), 'meetings>=100', (H.meetings>=100).sum(), 'p<0.05', (H.binom_p<0.05).sum(), 'q<0.05', (H.binom_q_bh<0.05).sum(), 'q<0.05 & >=100', ((H.binom_q_bh<0.05)&(H.meetings>=100)).sum())
m=H[H.major_pair_deviation_rank.notna()].sort_values('major_pair_deviation_rank')
print(m[['jockey1','jockey2','meetings','j1_ahead','j2_ahead','ties','j1_ahead_rate','mean_finish_diff_j2_minus_j1','binom_p','binom_q_bh','dominant_jockey']].head(10).round(4).to_string())
print(H.sort_values('meetings',ascending=False)[['jockey1','jockey2','meetings','j1_ahead_rate','binom_p','binom_q_bh']].head(5).round(4).to_string())
M=pd.read_csv('jockey_multidim_patterns.csv')
print(M.cut.value_counts())
a=M[(M.jockey=='全騎手')]
print(a[['cut','value','rides','win_rate','top3_rate','avg_finish']].round(4).to_string())
for cutname in ['騎手×3層','騎手×公式水分帯','騎手×枠番帯','騎手×斤量帯']:
    s=M[(M.cut==cutname)&(M.jockey!='全騎手')&(M.rides>=150)]
    base=M[(M.cut==cutname)&(M.jockey=='全騎手')].set_index('value').win_rate
    s=s.assign(base=s.value.map(base)); s=s.assign(diff=s.win_rate-s.base)
    print('==',cutname,'top'); print(s.sort_values('diff',ascending=False)[['jockey','value','rides','win_rate','base','diff','top3_rate']].head(5).round(4).to_string())
    print('== bottom'); print(s.sort_values('diff')[['jockey','value','rides','win_rate','base','diff','top3_rate']].head(3).round(4).to_string())
s=M[(M.cut=='騎手×予測BOX内外')&(M.jockey!='全騎手')]
ob=s[(s.value=='予測BOX外')&(s.rides>=300)].sort_values('top3_rate',ascending=False)
print('outbox top3'); print(ob[['jockey','rides','wins','win_rate','top3','top3_rate','mean_rank_gap']].head(6).round(4).to_string())
ib=s[(s.value.str.startswith('予測BOX内'))&(s.rides>=200)].sort_values('top3_rate')
print('inbox flop'); print(ib[['jockey','rides','wins','win_rate','top3','top3_rate','mean_rank_gap']].head(6).round(4).to_string())
tr=M[(M.cut=='騎手×厩舎')&(M.jockey!='全騎手')&(M.rides>=100)].sort_values('win_rate',ascending=False)
print('trainer'); print(tr[['jockey','value','rides','wins','win_rate','top3_rate']].head(6).round(4).to_string())
