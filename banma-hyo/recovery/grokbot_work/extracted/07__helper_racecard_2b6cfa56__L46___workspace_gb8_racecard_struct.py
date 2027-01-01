import re,sys
h=open(sys.argv[1],encoding='utf-8',errors='ignore').read()
i=h.find('第3競走'); print(h[i-1500:i+2500])
print('=========HORSE')
j=h.find('ロイヤルノチカラ'); print(h[j-3000:j+6000])
