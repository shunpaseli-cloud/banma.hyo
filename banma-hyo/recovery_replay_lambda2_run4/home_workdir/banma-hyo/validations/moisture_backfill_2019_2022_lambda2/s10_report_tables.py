#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""report_longhist_age4_diag.md の表を s10_*.csv から作る（s10_report_tables.md）。再計算なし。"""
import os, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
R=pd.read_csv(f'{OUT}/s10_results.csv',dtype={'period':str}); L=[]
def tab(df,cols,heads):
    s=['| '+' | '.join(heads)+' |','|'+'---|'*len(heads)]
    for _,r in df.iterrows(): s.append('| '+' | '.join('' if pd.isna(r[c]) else (f'{r[c]:.2f}' if isinstance(r[c],float) and c not in ('races','hits','zero') else str(int(r[c])) if isinstance(r[c],float) else str(r[c])) for c in cols)+' |')
    return '\n'.join(s)
x=R[R.period.isin(['2021-2023','2024-2026'])&(R.slice=='≥4歳平場')].copy(); x['hr']=x.hit_rate.map('{:.2f}%'.format)
T1=tab(x,['version','period','races','hits','hr','roi','roi_ex_top3','zero'],['版','期間','R','的中','的中率','回収率','上位3除き','0頭絡み'])
K=['P 前年起点（v4e型の分割）','A22 2022年起点固定（=v4e）','A20 2020年起点','A21 2021年起点','L19 2019年起点（拡大型）','L19 学習行の半減期3年']
x=R[R.period.isin(['2021-2023','2024-2026'])&(R.slice!='≥4歳平場')&R.version.isin(K)].copy(); x['hr']=x.hit_rate.map('{:.2f}%'.format)
T2=tab(x,['version','period','slice','races','hits','hr','roi','roi_ex_top3','zero'],['版','期間','水分帯','R','的中','的中率','回収率','上位3除き','0頭絡み'])
x=R[R.period.str.len().eq(4)&(R.slice=='≥4歳平場')].copy(); x['hr']=x.hit_rate.map('{:.2f}%'.format)
T3=tab(x,['version','period','races','hits','hr','roi','roi_ex_top3','zero'],['版','年','R','的中','的中率','回収率','上位3除き','0頭絡み'])
T4=tab(pd.read_csv(f'{OUT}/s10_turnover.csv'),['year','runners','share_hist_2019_2021','share_hist_5y_plus','share_feat_differs'],['年','出走（≥4歳平場）','2019〜2021年の履歴あり %','5年以上前の履歴あり %','長い履歴と前年起点で特徴が違う %'])
CD=pd.read_csv(f'{OUT}/s10_coldiff.csv'); cd=CD[CD.col.isin(['elo_0','elo_1','log_starts','w_minus_best_top3','best_top3_missing'])].pivot_table(index='col',columns='year',values='differ_pct').reset_index()
T5=tab(cd,['col']+[c for c in cd.columns if c!='col'],['列']+[f'{c}年' for c in cd.columns if c!='col'])
T6=tab(pd.read_csv(f'{OUT}/s10_elo_gap.csv'),['year','compare','elo1_corr','elo1_mean_abs_diff','log_starts_mean_diff'],['年','比べる相手','elo_1 の相関（L と相手）','elo_1 の平均絶対差','log_starts の平均差（L−相手）'])
T7=tab(pd.read_csv(f'{OUT}/s10_strata_old.csv'),['compare','bin','races','L_hits','B_hits','L_roi','B_roi','L_zero','B_zero'],['比較','レース内の2019〜2021年履歴馬の割合','R','L19 的中','相手 的中','L19 回収率','相手 回収率','L19 0頭','相手 0頭'])
ST=pd.read_csv(f'{OUT}/s10_strata.csv'); st=ST[ST.bin.str.contains('効いた|外れた|全レース')]
T8=tab(st,['period','bin','races','mean_old_share'],['期間','区分','R','2019〜2021年履歴馬の割合（レース平均）%'])
open(f'{OUT}/s10_report_tables.md','w',encoding='utf-8').write('\n\n'.join(f'## T{i}\n'+t for i,t in enumerate([T1,T2,T3,T4,T5,T6,T7,T8],1))+'\n')
print('ok')
