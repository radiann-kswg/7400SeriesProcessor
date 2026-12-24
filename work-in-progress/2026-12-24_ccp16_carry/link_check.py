"""gpu16.py の echo（書込みの前の確かめ方の比較）を、別の書き方で全部の組について数え直す。bit ごとの列で持ち、故障を 1 組ずつ当てる。numpy だけで、GPU は要らない。
使い方: python -B work-in-progress/2026-12-24_ccp16_carry/link_check.py （約 6 分）。gpu16.py の表と 1 つずつ同じになればよい"""
import numpy as np, itertools, collections, time
V=((np.arange(65536)[None]>>np.arange(16)[:,None])&1).astype(bool)
def wire(x,fs):
    x=x.copy()
    for f in fs:
        if f[0]=='橋': x[f[1]]=x[f[2]]=x[f[1]]&x[f[2]]
    for f in fs:
        if f[0]=='線': x[f[1]]=bool(f[2])
    return x
def reg(x,fs):
    x=x.copy()
    for f in fs:
        if f[0]=='持': x[f[1]]=bool(f[2])
    return x
def equal(a,b,fs):
    d=a!=b
    for f in fs:
        if f[0]=='比': d[f[1]]=False
    return ~d.any(0)
def returned(held,now,fs):
    x=held.copy()
    for f in fs:
        if f[0]=='残': x[8*f[1]:8*f[1]+8]=True
    for f in fs:
        if f[0]=='押': s=slice(8*f[1],8*f[1]+8); x[s]&=now[s]
    return wire(x,fs)
def run(form,fs):
    h=reg(wire(V,fs),fs)
    if form==0: ok=equal(wire(~V,fs),~h,fs)&equal(wire(np.roll(V,1,0),fs),np.roll(h,1,0),fs)
    else: ok=equal(returned(h,V,fs),V,fs)
    if form==2:
        for x in [0,65535]+[1<<i for i in range(16)]:
            b=np.array([[x>>i&1] for i in range(16)],bool); ok=ok&equal(returned(reg(wire(b,fs),fs),b,fs),b,fs)
        for i in range(16):
            n=V.copy(); n[i]=~n[i]; ok=ok&~equal(returned(h,n,fs),n,fs)
    return bool((ok&(h!=V).any(0)).any())
ONE=[(k,i,b) for k in('線','持') for i in range(16) for b in(0,1)]+[('橋',i,j) for i,j in itertools.combinations(range(16),2)]+[('比',i,1) for i in range(16)]
BACK=[(k,i,2) for k in('押','残') for i in(0,1)]
t=time.time()
for form,name in enumerate(('3 回送る','送り返す','送り返す＋始めの点検')):
    one=ONE+(BACK if form else []); two=[(f,g) for f,g in itertools.combinations(one,2) if f[:2]!=g[:2] or f[0]=='橋']
    hit=collections.Counter('＋'.join(sorted(x[0] for x in f)) for f in two if run(form,f))
    print(f'{name}: 1 か所 {sum(run(form,[f]) for f in one)}/{len(one)}、2 か所 {sum(hit.values())}/{len(two):,} {dict(hit)}、{time.time()-t:.0f} 秒',flush=True)
