import pickle
S1=pickle.load(open('_stage1.pkl','rb')); SB=pickle.load(open('_stage1_boxes.pkl','rb'))
print(S1['best']['案4'])
ref=SB['variant_boxes'][('案4', S1['best']['案4'])]
bb=SB['BOX_base']
print('ref none', sum(b is None for b in ref), 'diff vs base', sum(tuple(a)!=tuple(b) for a,b in zip(ref,bb)))
import pandas as pd
G=pd.DataFrame(S1['grid_rows'])
print(G[(G.proposal=='案4')&(G.variant==S1['best']['案4'])&(G.layer=='3層合計')][['period','hits','boxes_changed']])
