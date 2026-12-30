from lib import *
def zz(d,Rr=.15):
    """종가 기준 되돌림 Rr로 꼭지와 바닥을 찾는다(그림 표시용)"""
    h,l=d['h'].to_numpy(),d['l'].to_numpy(); c=d['c'].to_numpy(); P=[]; dr=0; ei=0; hi=0; lo=0
    for i in range(1,len(c)):
        if dr==0:
            if h[i]>h[hi]: hi=i
            if l[i]<l[lo]: lo=i
            if c[i]>=l[lo]*(1+Rr): P.append((lo,l[lo],-1)); dr=1; ei=i
            elif c[i]<=h[hi]*(1-Rr): P.append((hi,h[hi],1)); dr=-1; ei=i
        elif dr==1:
            if h[i]>h[ei]: ei=i
            if c[i]<=h[ei]*(1-Rr): P.append((ei,h[ei],1)); dr=-1; ei=i
        else:
            if l[i]<l[ei]: ei=i
            if c[i]>=l[ei]*(1+Rr): P.append((ei,l[ei],-1)); dr=1; ei=i
    P.append((ei,(h if dr==1 else l)[ei],dr)); return P
if __name__=='__main__':
    for c,a,b,r in (('000660','2025-04-01','2026-12-29',.15),('012450','2023-09-01','2025-07-31',.10),('035420','2023-01-02','2025-06-30',.12),('035720','2018-06-01','2025-12-31',.25)):
        d=daily(c,a,b); print(D['name'][c]); print([(d['d'][i].strftime('%y-%m-%d'),round(p),k) for i,p,k in zz(d,r)])
    d=daily('035420','2022-06-01','2025-06-30'); g=(d.m20>d.m60)&(d.m20.shift(1)<=d.m60.shift(1)); x=(d.m20<d.m60)&(d.m20.shift(1)>=d.m60.shift(1)); print('NAVER 골든',[(t.strftime('%y-%m-%d'),round(c)) for t,c in zip(d.d[g],d.c[g])]); print('데드',[(t.strftime('%y-%m-%d'),round(c)) for t,c in zip(d.d[x],d.c[x])])
