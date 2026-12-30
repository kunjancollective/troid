# Fixed before running. Liquidity hunts at named levels, and support/resistance bounces and breaks. 4h, 20 crypto assets.
# Pivots: a high (low) above (below) the 3 bars each side, known 3 bars later. ATR(14). One position per asset per test.
# HUNT: price trades through a level and closes back inside in the same bar; enter next open; stop 0.1 ATR past the wick.
#   levels: prior UTC day high/low | prior UTC week high/low | equal highs/lows (2+ unbroken pivots within 0.25 ATR, last 120 bars)
# ZONE: 3+ pivots of either kind within 0.5 ATR of each other in the last 180 bars.
#   BOUNCE: from above, low enters the zone and the bar closes above it (support); mirrored for resistance. stop 0.5 ATR past the zone.
#   BREAK: close beyond the zone by 0.25 ATR after the prior close was inside it or on its other side. stop 0.5 ATR past its far edge.
# Exits as sweep_test: half 1R, half 2R, breakeven after the first, 42 bars, 0.04% a side, stop first within a bar.
import bisect
src=open('backtest/studies/sweep_test.py').read().split("random.seed(1)")[0];exec(src)
random.seed(3);N=['hunt: prior day','hunt: prior week','hunt: equal highs/lows','bounce off support/resistance','break of support/resistance']
T={k:[] for k in N};R={k:[] for k in N};pos={k:0 for k in N}
fs=[f for f in sorted(glob.glob('backtest/data/*USDT_4h.csv')) if 'PAXG' not in f]
for f in fs:
    b=load(f);n=len(b);tr=[0]+[max(b[i][2],b[i-1][4])-min(b[i][3],b[i-1][4]) for i in range(1,n)]
    D={};W={}
    for t,o,h,l,c in b:
        for M,k in((D,t//86400),(W,(t//86400+3)//7)):
            a=M.get(k);M[k]=(max(a[0],h),min(a[1],l)) if a else (h,l)
    H=[];L=[];busy={k:0 for k in N};own={k:[] for k in N};wid={k:[] for k in N}
    for i in range(200,n-1):
        t,o,h,l,c=b[i];atr=sum(tr[i-13:i+1])/14;j=i-3
        if all(b[j][2]>b[x][2] for x in range(j-3,j+4) if x!=j):H.append((j,b[j][2]))
        if all(b[j][3]<b[x][3] for x in range(j-3,j+4) if x!=j):L.append((j,b[j][3]))
        H=[x for x in H if x[0]>i-180];L=[x for x in L if x[0]>i-180]
        def go(k,s,stop):
            q=sim(b,i+1,s,stop)
            if not q:return
            e=b[i+1][1];wid[k].append((s,abs(e-stop)/e))
            if i>=busy[k]:own[k].append((t,q[0]));busy[k]=q[1]
        def hunt(k,hi,lo):
            up=hi is not None and h>hi>c and o<hi;dn=lo is not None and l<lo<c and o>lo
            if dn and not up:go(k,1,l-.1*atr)
            elif up and not dn:go(k,-1,h+.1*atr)
        d=D.get(t//86400-1);w=W.get((t//86400+3)//7-1)
        if d:hunt(N[0],*d)
        if w:hunt(N[1],*w)
        def eq(P,s):
            Q=sorted(p for x,p in P if x>i-120 and all((b[y][2]<=p if s>0 else b[y][3]>=p) for y in range(x+1,i)));best=None
            for a,z in zip(Q,Q[1:]):
                if z-a<=.25*atr:
                    m=z if s>0 else a
                    if best is None or abs(m-c)<abs(best-c):best=m
            return best
        hunt(N[2],eq(H,1),eq(L,-1))
        P=sorted(p for _,p in H+L);pc=b[i-1][4]
        for a in range(len(P)-2):
            z=bisect.bisect_right(P,P[a]+.5*atr)
            if z-a<3:continue
            lo,hi=P[a],P[z-1]
            if pc>hi and l<=hi and c>hi:go(N[3],1,lo-.5*atr);break
            if pc<lo and h>=lo and c<lo:go(N[3],-1,hi+.5*atr);break
            if pc<=hi and c>hi+.25*atr:go(N[4],1,lo-.5*atr);break
            if pc>=lo and c<lo-.25*atr:go(N[4],-1,hi+.5*atr);break
    for k in N:
        T[k]+=own[k];pos[k]+=sum(r for _,r in own[k])>0
        for s,w_ in wid[k]*3:
            i=random.randrange(200,n-50);q=sim(b,i,s,b[i][1]*(1-s*w_))
            if q:R[k].append((b[i][0],q[0]))
cut=1735689600
for k in N:
    stat(T[k],k);stat(R[k],'   random, same stops');stat([x for x in T[k] if x[0]<cut],'   2021-2024');stat([x for x in T[k] if x[0]>=cut],'   2025-2026');print('    assets positive',pos[k],'of',len(fs))
