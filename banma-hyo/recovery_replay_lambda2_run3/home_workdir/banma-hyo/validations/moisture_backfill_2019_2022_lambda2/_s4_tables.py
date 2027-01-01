import pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',200)
R=pd.read_csv('s4_eval_run_1/results.csv')
x=R[R.rule.isin(['基準','main_2020_2023|本命条件つき（全族）','sens_2020_2022|本命条件つき|F1_過去成績の加点','main_2020_2023|本命条件つき|F1_過去成績の加点'])&(R.kind!='通算')]
print(x[['rule','scope','kind','slice','races','hits','roi','roi_ex_top3','zero','d_hits','d_roi','d_zero']].to_string(index=False))
G=pd.read_csv('s4_selection_grid.csv'); g=G[G.selection=='main_2020_2023']
for c in ['timeP1|z_time_best3|(0.8, 0.0)','bonus|owner|0.15','bonus|dnf+owner|0.15']:
    print(g[g.cand==c][['cand','d_hits','d_roi','d_hits_2020_2022','d_roi_2020_2022','d_hits_2023','d_roi_2023']].to_string(index=False))
st=g[(g.d_hits_2020_2022>=0)&(g.d_roi_2020_2022>=0)&(g.d_hits_2023>=0)&(g.d_roi_2023>=0)]
print('両区間で的中・回収率とも非負',len(st)); print(st.sort_values('composite',ascending=False).head(10)[['family','cand','d_hits','d_roi','d_roi_ex_top3','d_hits_2020_2022','d_roi_2020_2022','d_hits_2023','d_roi_2023','d_zero']].to_string(index=False))
print(g.groupby('family').agg(n=('cand','size'),ok=('ok_all_three','sum'),pos2023=('d_roi_2023',lambda s:(s>0).sum())).to_string())
h=g[g.family=='F2_H2減点'][['cand','d_hits','d_roi','d_roi_ex_top3','d_zero']]; print(h.to_string(index=False))
