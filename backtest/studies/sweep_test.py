# fixed before running: 4h, sweep of prior 20-bar extreme that closes back inside; enter next open;
# stop 0.1 ATR beyond wick; half at 1R, half at 2R, stop to breakeven after TP1; stop assumed first in a bar;
# 0.04%/side; 42-bar cap; one position per asset. B = same, only with the 200-bar average. R = random entries, same stop widths.
import csv,glob,math,random,collections
def load(f):
    r=[l for l in csv.reader(open(f)) if len(l)==5 and l[0].isdigit()]
    return [(int(a),*map(float,b)) for a,*b in r]
def sim(b,i,s,stop):
    e=b[i][1];risk=(e-stop)*s
    if risk<=e*0.002:return None
    cost=e*0.0008/risk;half=False;st=stop;out=0
    for j in range(i,min(i+42,len(b))):
        o,h,l,c=b[j][1:]
        adv=l if s>0 else h;fav=h if s>0 else l
        if (adv-st)*s<=0:
            px=min(o,st) if s>0 else max(o,st)
            return out+(px-e)*s/risk*(.5 if half else 1)-cost,j
        if not half and (fav-e)*s>=risk: half=True;out=.5;st=e
        if half and (fav-e)*s>=2*risk: return out+1-cost,j
    return out+(c-e)*s/risk*(.5 if half else 1)-cost,j
def stat(x,name):
    n=len(x);
    if n<30: print(name,n,'insufficient');return
    m=sum(r for _,r in x)/n;d=collections.defaultdict(float)
    for t,r in x:d[t//86400]+=r-m
    se=math.sqrt(sum(v*v for v in d.values()))/n
    print(f"{name:28s} n={n:5d} mean={m:+.3f}R CI[{m-1.96*se:+.3f},{m+1.96*se:+.3f}] win={sum(r>0 for _,r in x)/n:.0%}")
random.seed(1);A=[];B=[];R=[];per={}
fs=[f for f in glob.glob('backtest/data/*USDT_4h.csv') if 'PAXG' not in f]
for f in fs:
    b=load(f);k=f.split('/')[-1].split('_')[0];n=len(b);tr=[0]+[max(b[i][2],b[i-1][4])-min(b[i][3],b[i-1][4]) for i in range(1,n)]
    ps=[0]
    for x in b:ps.append(ps[-1]+x[4])
    ba=bb=0;a0=len(A);wid=[]
    for i in range(200,n-1):
        lo=min(x[3] for x in b[i-20:i]);hi=max(x[2] for x in b[i-20:i]);atr=sum(tr[i-13:i+1])/14
        o,h,l,c=b[i][1:]
        s=1 if l<lo<c else 0
        if h>hi>c: s=0 if s else -1
        if not s: continue
        st=l-.1*atr if s>0 else h+.1*atr;ma=(ps[i+1]-ps[i-199])/200
        q=sim(b,i+1,s,st)
        if not q: continue
        wid.append((s,abs(b[i+1][1]-st)/b[i+1][1]))
        if i>=ba:A.append((b[i][0],q[0]));ba=q[1]
        if i>=bb and (c-ma)*s>0:B.append((b[i][0],q[0]));bb=q[1]
    for s,w in wid*3:
        i=random.randrange(200,n-50);e=b[i][1];q=sim(b,i,s,e*(1-s*w))
        if q:R.append((b[i][0],q[0]))
    per[k]=(len(A)-a0,sum(r for _,r in A[a0:])/max(1,len(A)-a0))
stat(A,'A sweep, all');stat(B,'B sweep with trend');stat(R,'random, same stops')
cut=1735689600
for n,x in(('A',A),('B',B)):stat([y for y in x if y[0]<cut],n+' 2021-2024');stat([y for y in x if y[0]>=cut],n+' 2025-2026')
print(len(fs),sum(v[1]>0 for v in per.values()),{k:(v[0],round(v[1],3)) for k,v in per.items()})
