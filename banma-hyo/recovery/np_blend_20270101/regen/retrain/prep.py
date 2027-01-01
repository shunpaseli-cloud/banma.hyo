
B='/workspace/banma-hyo/recovery/np_blend_20270101/regen'
s=open('/workspace/banma-hyo/validations/retrain_prevweight_jockey_20261228/retrain_and_rank.py.recovered_full').read()
s=s.replace("HERE = os.path.dirname(os.path.abspath(__file__))", "HERE = '%s/retrain/out'" % B)
s=s.replace("sys.path.insert(0, IMP)", "sys.path.insert(0, '%s/retrain/bc')" % B)
s=s.replace("ref = np.load(f'{IMP}/_wf_models.npz', allow_pickle=True)", "ref = np.load('%s/wf_models/_wf_models.npz', allow_pickle=True)" % B)
cut=s.find("# production card 252R")
end=s.find("# per-race boxes")
assert cut>0 and end>cut
s=s[:cut]+"# [regen] card252 JS reference block skipped\nCMP = pd.DataFrame(rows)\nCMP.to_csv(os.path.join(HERE, 'comparison_before_after.csv'), index=False, encoding='utf-8-sig')\n\n"+s[end:]
cut2=s.find("OLD = pd.read_csv(f'{IMP}/feature29_ranking.csv')")
assert cut2>0
s=s[:cut2]+"print('[regen] stopped before ranking')\n"
open(B+'/retrain/retrain_regen.py','w').write(s)
print('ok')
