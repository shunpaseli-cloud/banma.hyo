import sys; sys.path.insert(0,'/workspace/banma-hyo/ops/prod')
import importlib.util
spec=importlib.util.spec_from_file_location('bd','/workspace/banma-hyo/ops/prod/build_day.py'); bd=importlib.util.module_from_spec(spec); spec.loader.exec_module(bd)
# 土台 [9,6,4,8,1] NP [8,4,9,1,6]: 和 9:1+3=4, 6:2+5=7, 4:3+2=5, 8:4+1=5, 1:5+4=9 → 9, 4(和5 土台3位), 8(和5 土台4位)
assert bd.borda_r1([9,6,4,8,1],[8,4,9,1,6])[0]==[9,4,8]
# 同点・同じ土台順位は無いので、馬番タイブレークは土台順位が同じときのみ（仕様どおり土台→馬番）
assert bd.borda_r1([3,1,2],[1,2,3])[0]==[1,3,2]  # 和 3:1+3=4,1:2+1=3,2:3+2=5 → 1,3,2
assert bd.borda_r1([1,2,3],[3,2,1])[0]==[1,2,3]  # 全員和4 → 土台順
r,err=bd.borda_r1([1,2,3,4],[1,2,3]); assert r is None and '4' in err
print('borda tests ok')
