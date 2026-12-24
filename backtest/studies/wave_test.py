# Fixed before running. Source of rules: hyperflowtrading.io (Frost & Prechter's rules). 4h, 20 crypto assets.
# Pivots: a swing ends when price closes k x ATR(14) back from its extreme (k=3; 2 and 4 reported as neighbours). No look-ahead.
# S2 end of wave 2: retraces 50-61.8% of wave 1. stop = start of wave 1. targets = 1.0 and 1.618 x wave 1 from wave 2's end.
# S4 end of wave 4: all three rules hold, wave 4 retraces 23.6-50% of wave 3. stop = end of wave 1. targets 0.618 and 1.0 x wave 1.
# enter next open; half at each target; stop to breakeven after the first; stop first within a bar; 0.04%/side; 180-bar cap.
import sys,glob,random,math
src=open('backtest/studies/sweep_test.py').read().split("random.seed(1)")[0];exec(src)
def sim2(b,i,s,stop,t1,t2,cap=180):
    e=b[i][1];risk=(e-stop)*s
    if risk<=e*.002 or (t1-e)*s<=0:return None
    cost=e*.0008/risk;half=False;st=stop;out=0
    for j in range(i,min(i+cap,len(b))):
        o,h,l,c=b[j][1:];adv,fav=(l,h) if s>0 else (h,l)
        if (adv-st)*s<=0:
            px=min(o,st) if s>0 else max(o,st);return out+(px-e)*s/risk*(.5 if half else 1)-cost,j
        if not half and (fav-t1)*s>=0:half=True;out=.5*(t1-e)*s/risk;st=e
        if half and (fav-t2)*s>=0:return out+.5*(t2-e)*s/risk-cost,j
    return out+(c-e)*s/risk*(.5 if half else 1)-cost,j
def run(k):
    S={2:[],4:[]};R={2:[],4:[]};random.seed(7);pos={2:{},4:{}}
    for f in sorted(x for x in glob.glob('backtest/data/*USDT_4h.csv') if 'PAXG' not in x):
        b=load(f);n=len(b);name=f.split('/')[-1].split('_')[0]
        tr=[b[0][2]-b[0][3]]+[max(b[i][2],b[i-1][4])-min(b[i][3],b[i-1][4]) for i in range(1,n)]
        P=[];d=1;ext=b[14][2];busy={2:0,4:0};own={2:[],4:[]};spec={2:[],4:[]}
        for i in range(15,n-1):
            atr=sum(tr[i-13:i+1])/14;o,h,l,c=b[i][1:];new=False
            if d>0:
                if h>ext:ext=h
                elif ext-c>=k*atr:P.append(ext);d=-1;ext=min(x[3] for x in b[i-3:i+1]) if 0 else l;new=True
            else:
                if l<ext:ext=l
                elif c-ext>=k*atr:P.append(ext);d=1;ext=h;new=True
            if not new:continue
            s=d   # an up-turn just confirmed a low: look for longs
            def go(w,stop,t1,t2):
                e=b[i+1][1]
                if (e-stop)*s<=0:return
                q=sim2(b,i+1,s,stop,t1,t2)
                if not q:return
                spec[w].append((s,(e-stop)/e,(t1-e)/e,(t2-e)/e))
                if i>=busy[w]:own[w].append((b[i][0],q[0]));busy[w]=q[1]
            if len(P)>=3:
                a,q1,c2=P[-3:];w1=(q1-a)*s
                if w1>0 and (c2-a)*s>0 and .5<=(q1-c2)*s/w1<=.618: go(2,a,c2+s*w1,c2+s*1.618*w1)
            if len(P)>=5:
                p0,p1,p2,p3,p4=P[-5:];w1=(p1-p0)*s;w3=(p3-p2)*s
                if w1>0 and (p2-p0)*s>0 and (p3-p1)*s>0 and (p4-p1)*s>0 and w3>w1 and .236<=(p3-p4)*s/w3<=.5: go(4,p1,p4+s*.618*w1,p4+s*w1)
        for w in(2,4):
            S[w]+=own[w];pos[w][name]=own[w]
            for s,a,t1,t2 in spec[w]*8:
                i=random.randrange(200,n-190);e=b[i][1];q=sim2(b,i,s,e*(1-a),e*(1+t1),e*(1+t2))
                if q:R[w].append((b[i][0],q[0]))
    return S,R,pos
cut=1735689600
for k in(3,2,4):
    S,R,pos=run(k);print('k',k)
    for w in(2,4):
        stat(S[w],f'  end of wave {w}');stat(R[w],f'  random, same stops/targets {w}')
        if k==3:
            stat([x for x in S[w] if x[0]<cut],'     2021-2024');stat([x for x in S[w] if x[0]>=cut],'     2025-2026')
            print('     assets positive',sum(sum(r for _,r in v)>0 for v in pos[w].values()),'of',len(pos[w]))
