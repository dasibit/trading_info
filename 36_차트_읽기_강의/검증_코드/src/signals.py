"""차트 신호를 코스피·코스닥 전 종목에서 센다.
신호가 나온 날 장이 끝난 뒤 알았다고 보고 다음 날 시가에 사서 5·20·60거래일 뒤 종가까지 본다.
같은 날 조건에 맞는 모든 종목의 평균과 견줘 차이를 낸다."""
import numpy as np, pandas as pd, numba as nb, pickle, json, sys
D=pickle.load(open('data/meta.pkl','rb')); P=pd.read_parquet('data/panel.parquet'); days=D['days']; ND=len(days)
O,H,L,C=[P[k].to_numpy() for k in('aO','aH','aL','aC')]; V=P['Volume'].to_numpy(); A=P['Amount'].to_numpy(); RC=P['Close'].to_numpy(); hal=P['hal'].to_numpy(); T=P['t'].to_numpy()
cd=P['Code'].to_numpy(); st=np.r_[0,np.flatnonzero(cd[1:]!=cd[:-1])+1]; en=np.r_[st[1:],len(cd)]; N=len(cd)
code=cd[st]
@nb.njit(cache=True)
def sma(x,n):
    r=np.full(len(x),np.nan); s=0.
    for i in range(len(x)):
        s+=x[i]
        if i>=n: s-=x[i-n]
        if i>=n-1: r[i]=s/n
    return r
@nb.njit(cache=True)
def ema(x,n):
    r=np.empty(len(x)); a=2/(n+1); r[0]=x[0]
    for i in range(1,len(x)): r[i]=a*x[i]+(1-a)*r[i-1]
    return r
@nb.njit(cache=True)
def std(x,n):
    r=np.full(len(x),np.nan)
    for i in range(n-1,len(x)):
        m=0.
        for j in range(i-n+1,i+1): m+=x[j]
        m/=n; s=0.
        for j in range(i-n+1,i+1): s+=(x[j]-m)**2
        r[i]=(s/n)**.5
    return r
@nb.njit(cache=True)
def hh(x,n,sg):   # 직전 n일(오늘 제외)의 최고(sg=1)나 최저(sg=-1)
    r=np.full(len(x),np.nan)
    for i in range(n,len(x)):
        m=x[i-n]*sg
        for j in range(i-n+1,i): 
            if x[j]*sg>m: m=x[j]*sg
        r[i]=m*sg
    return r
@nb.njit(cache=True)
def rsi(c,n):
    r=np.full(len(c),np.nan); u=0.; d=0.
    for i in range(1,len(c)):
        x=c[i]-c[i-1]; p=max(x,0.); q=max(-x,0.)
        if i<=n:
            u+=p/n; d+=q/n
        else: u=(u*(n-1)+p)/n; d=(d*(n-1)+q)/n
        if i>=n: r[i]=100.*u/(u+d) if u+d>0 else 50.
    return r
@nb.njit(cache=True)
def first(x,g):   # 최근 g일 안에 같은 신호가 없던 첫날만
    r=np.zeros(len(x),nb.boolean); k=-10**9
    for i in range(len(x)):
        if x[i]:
            if i-k>g: r[i]=True
            k=i
    return r
@nb.njit(cache=True)
def zig(o,h,l,c,R):
    """지그재그: R만큼 되돌리면 앞의 꼭지나 바닥을 확정한다. 확정된 날에만 그 사실을 안다고 본다.
    돌려주는 것: 이중바닥, 이중천장, 역머리어깨, 머리어깨 신호(넥라인을 종가로 넘은 첫날)와 바닥·꼭지 목록"""
    n=len(c); db=np.zeros(n,nb.boolean); dt=db.copy(); ih=db.copy(); hs=db.copy(); inf=np.zeros((n,6))
    pi=np.empty(n+2,nb.int64); pv=np.empty(n+2); pk=np.empty(n+2,nb.int64); pc=np.empty(n+2,nb.int64); m=0
    d=0; ei=0; ev=c[0]; hi=h[0]; hii=0; lo=l[0]; loi=0; ub=ud=ui=uh=-1
    for i in range(1,n):
        if d==0:
            if h[i]>hi: hi=h[i]; hii=i
            if l[i]<lo: lo=l[i]; loi=i
            if c[i]>=lo*(1+R): pi[m]=loi; pv[m]=lo; pk[m]=-1; pc[m]=i; m+=1; d=1; ei=i; ev=h[i]
            elif c[i]<=hi*(1-R): pi[m]=hii; pv[m]=hi; pk[m]=1; pc[m]=i; m+=1; d=-1; ei=i; ev=l[i]
        elif d==1:
            if h[i]>ev: ev=h[i]; ei=i
            if c[i]<=ev*(1-R): pi[m]=ei; pv[m]=ev; pk[m]=1; pc[m]=i; m+=1; d=-1; ei=i; ev=l[i]
        else:
            if l[i]<ev: ev=l[i]; ei=i
            if c[i]>=ev*(1+R): pi[m]=ei; pv[m]=ev; pk[m]=-1; pc[m]=i; m+=1; d=1; ei=i; ev=h[i]
        if m>=4:
            # 이중바닥: 꼭지0 > 바닥1, 꼭지1, 바닥2(마지막 확정)
            if pk[m-1]==-1 and ub!=pi[m-1]:
                b2,t1,b1,t0=pv[m-1],pv[m-2],pv[m-3],pv[m-4]; w=pi[m-1]-pi[m-3]
                if c[i]>t1 and c[i-1]<=t1:
                    if abs(b2/b1-1)<=.04 and t1/min(b1,b2)-1>=.08 and 10<=w<=120 and t0>=t1*1.05 and i-pi[m-1]<=60:
                        db[i]=True; inf[i,0]=pi[m-3]; inf[i,1]=pi[m-2]; inf[i,2]=pi[m-1]; inf[i,3]=t1; inf[i,4]=min(b1,b2)
                    ub=pi[m-1]
            if pk[m-1]==1 and ud!=pi[m-1]:
                b2,t1,b1,t0=pv[m-1],pv[m-2],pv[m-3],pv[m-4]; w=pi[m-1]-pi[m-3]
                if c[i]<t1 and c[i-1]>=t1:
                    if abs(b2/b1-1)<=.04 and max(b1,b2)/t1-1>=.08 and 10<=w<=120 and t0<=t1*.95 and i-pi[m-1]<=60:
                        dt[i]=True; inf[i,0]=pi[m-3]; inf[i,1]=pi[m-2]; inf[i,2]=pi[m-1]; inf[i,3]=t1; inf[i,4]=max(b1,b2)
                    ud=pi[m-1]
        if m>=6:
            if pk[m-1]==-1 and ui!=pi[m-1]:   # 역머리어깨: 바닥1 꼭지1 바닥2(머리) 꼭지2 바닥3
                s3,n2,hd,n1,s1,p0=pv[m-1],pv[m-2],pv[m-3],pv[m-4],pv[m-5],pv[m-6]
                nl=n2+(n2-n1)/(pi[m-2]-pi[m-4])*(i-pi[m-2]); np_=n2+(n2-n1)/(pi[m-2]-pi[m-4])*(i-1-pi[m-2])
                if c[i]>nl and c[i-1]<=np_:
                    if hd<=min(s1,s3)*.97 and abs(s3/s1-1)<=.06 and abs(n2/n1-1)<=.06 and p0>=max(n1,n2)*1.03 and 20<=pi[m-1]-pi[m-5]<=180 and i-pi[m-1]<=60:
                        ih[i]=True; inf[i,0]=pi[m-5]; inf[i,1]=pi[m-4]; inf[i,2]=pi[m-3]; inf[i,3]=pi[m-2]; inf[i,4]=pi[m-1]; inf[i,5]=nl
                    ui=pi[m-1]
            if pk[m-1]==1 and uh!=pi[m-1]:
                s3,n2,hd,n1,s1,p0=pv[m-1],pv[m-2],pv[m-3],pv[m-4],pv[m-5],pv[m-6]
                nl=n2+(n2-n1)/(pi[m-2]-pi[m-4])*(i-pi[m-2]); np_=n2+(n2-n1)/(pi[m-2]-pi[m-4])*(i-1-pi[m-2])
                if c[i]<nl and c[i-1]>=np_:
                    if hd>=max(s1,s3)*1.03 and abs(s3/s1-1)<=.06 and abs(n2/n1-1)<=.06 and p0<=min(n1,n2)*.97 and 20<=pi[m-1]-pi[m-5]<=180 and i-pi[m-1]<=60:
                        hs[i]=True; inf[i,0]=pi[m-5]; inf[i,1]=pi[m-4]; inf[i,2]=pi[m-3]; inf[i,3]=pi[m-2]; inf[i,4]=pi[m-1]; inf[i,5]=nl
                    uh=pi[m-1]
    return db,dt,ih,hs,inf,pi[:m].copy(),pv[:m].copy(),pk[:m].copy(),pc[:m].copy()
G=1+1e-7   # 같은 값의 소수점 오차 허용
NM=['장대양봉','장대음봉','망치형','유성형','상승장악형','하락장악형','적삼병','흑삼병','샛별형','석별형','도지(하락 뒤)','도지(상승 뒤)',
 '골든크로스 5·20','골든크로스 20·60','데드크로스 20·60','정배열 완성','역배열 완성','200일선 회복','200일선 이탈',
 '20일 신고가','52주 신고가','52주 신고가+거래량 3배','52주 신저가','좁은 박스 돌파','거래량 5배 상승','거래량 5배 하락',
 'RSI 30 아래','RSI 70 위','MACD 상향 교차','MACD 하향 교차','볼린저 아래 이탈','볼린저 위 돌파','이격도 120 이상','이격도 80 이하',
 '이중바닥 돌파','이중천장 이탈','역머리어깨 돌파','머리어깨 이탈']
S=np.zeros((N,len(NM)),bool); F={h:np.full(N,np.nan) for h in(5,20,60)}; U=np.zeros(N,bool); X={k:np.full(N,np.nan,'float32') for k in('rsi','stoch','cci','pb','disp','roc','macdh','ma20','ma60','ma150','ma200','pos52','volr','atr','rng20','ret20','bb')}
PT={}
for a,b in zip(st,en):
    n=b-a
    if n<130: continue
    o,h,l,c,v,am,rc,hl,t=[z[a:b] for z in(O,H,L,C,V,A,RC,hal,T)]
    # 앞으로의 수익률: 다음 날 시가 → h일 뒤 종가. 상장폐지면 마지막 가격
    dead=t[-1]<ND-1
    for k in F:
        j=np.minimum(np.arange(n)+k,n-1); ok=(np.arange(n)+k<n)|dead; nx=np.minimum(np.arange(n)+1,n-1); r=c[j]/o[nx]-1; r[~ok]=np.nan; r[hl[nx]]=np.nan; r[-1]=np.nan; F[k][a:b]=r
    m5,m20,m60,m120,m150,m200=[sma(c,k) for k in(5,20,60,120,150,200)]; v20=sma(v,20); a20=sma(am,20); hc=sma(hl.astype('float64'),20)
    U[a:b]=(np.arange(n)>=250)&(hc==0)&(a20>=5e8)&(rc>=1000)
    p=np.r_[c[0],c[:-1]]; bd=np.abs(c-o); rg=h-l; up=h-np.maximum(o,c); lw=np.minimum(o,c)-l; e=1e-9
    def lag(x,k=1): return np.r_[np.full(k,np.nan),x[:-k]]
    r10=lag(c)/lag(c,11)-1; dn=(lag(c)<lag(m20))&(r10<=-.10); ups=(lag(c)>lag(m20))&(r10>=.10)
    o1,c1,o2,c2=lag(o),lag(c),lag(o,2),lag(c,2); bull=c>o*G; bear=c*G<o; bp=bd/np.maximum(o,e)
    s=np.zeros((n,len(NM)),bool); g=lambda k,x,f=0: s.__setitem__((slice(None),NM.index(k)),first(np.asarray(x,bool),f) if f else np.asarray(x,bool))
    g('장대양봉',bull&(bp>=.07-1e-9)&(up<=.25*bd+1e-7*c)); g('장대음봉',bear&(bp>=.07-1e-9)&(lw<=.25*bd+1e-7*c))
    g('망치형',dn&(lw>=2*bd)&(up<=.1*rg)&(rg>=.03*p)&(lw>=.6*rg)); g('유성형',ups&(up>=2*bd)&(lw<=.1*rg)&(rg>=.03*p)&(up>=.6*rg))
    g('상승장악형',dn&bull&(c1<o1)&((o1-c1)/o1>=.01-1e-9)&(o<=c1*G)&(c*G>=o1)); g('하락장악형',ups&bear&(c1>o1)&((c1-o1)/o1>=.01-1e-9)&(o*G>=c1)&(c<=o1*G))
    b3=bull&(bp>=.015)&(c>c1*G); s3=bear&(bp>=.015)&(c*G<c1); g('적삼병',b3&(np.r_[False,b3[:-1]])&(np.r_[False,False,b3[:-2]]),5); g('흑삼병',s3&(np.r_[False,s3[:-1]])&(np.r_[False,False,s3[:-2]]),5)
    dn2=np.r_[False,False,dn[:-2]]|dn; up2=np.r_[False,False,ups[:-2]]|ups
    g('샛별형',dn2&(c2<o2*.97)&(np.abs(c1-o1)<=.01*o1)&(np.maximum(o1,c1)<c2)&bull&(c>(o2+c2)/2)); g('석별형',up2&(c2>o2*1.03)&(np.abs(c1-o1)<=.01*o1)&(np.minimum(o1,c1)>c2)&bear&(c<(o2+c2)/2))
    dj=(bd<=.1*rg)&(rg>=.03*p); g('도지(하락 뒤)',dn&dj); g('도지(상승 뒤)',ups&dj)
    x=lambda q,w: (q>w*G)&(lag(q)<=lag(w)*G)
    g('골든크로스 5·20',x(m5,m20)); g('골든크로스 20·60',x(m20,m60)); g('데드크로스 20·60',x(m60,m20))
    g('정배열 완성',(m5>m20)&(m20>m60)&(m60>m120),20); g('역배열 완성',(m5<m20)&(m20<m60)&(m60<m120),20)
    g('200일선 회복',x(c,m200)&(hh(np.where(np.isnan(m200),1.,(c>m200)*1.),20,1)==0)); g('200일선 이탈',x(m200,c)&(hh(np.where(np.isnan(m200),1.,(c<m200)*1.),20,1)==0))
    h20,h60,l60,h250,l250=hh(h,20,1),hh(h,60,1),hh(l,60,-1),hh(h,250,1),hh(l,250,-1); vr=v/np.maximum(lag(v20),1)
    g('20일 신고가',c>h20*G,20); n52=first(np.asarray(c>h250*G,bool),60); g('52주 신고가',n52); g('52주 신고가+거래량 3배',n52&(vr>=3)); g('52주 신저가',c*G<l250,60)
    g('좁은 박스 돌파',(c>h60*G)&(h60/l60-1<=.20),20); ch=c/p-1; g('거래량 5배 상승',(vr>=5)&(ch>=.05)); g('거래량 5배 하락',(vr>=5)&(ch<=-.05))
    rs=rsi(c,14); g('RSI 30 아래',(rs<30)&(lag(rs)>=30)); g('RSI 70 위',(rs>70)&(lag(rs)<=70))
    mc=ema(c,12)-ema(c,26); sg=ema(mc,9); y=lambda q,w:(q-w>1e-7*c)&(lag(q)-lag(w)<=1e-7*lag(c)); g('MACD 상향 교차',y(mc,sg)); g('MACD 하향 교차',y(sg,mc))
    sd=std(c,20); g('볼린저 아래 이탈',(c*G<m20-2*sd)&(lag(c)*G>=lag(m20-2*sd))); g('볼린저 위 돌파',(c>(m20+2*sd)*G)&(lag(c)<=lag(m20+2*sd)*G))
    g('이격도 120 이상',c/m20>=1.2,10); g('이격도 80 이하',c/m20<=.8,10)
    db,dt,ih,hs,inf,pi,pv,pk,pc=zig(o,h,l,c,.07); g('이중바닥 돌파',db); g('이중천장 이탈',dt); g('역머리어깨 돌파',ih); g('머리어깨 이탈',hs)
    S[a:b]=s; PT[cd[a]]=(inf[(db|dt|ih|hs)],np.flatnonzero(db|dt|ih|hs),pi,pv,pk,pc)
    hx,lx=hh(np.r_[h[1:],h[-1]],14,1),hh(np.r_[l[1:],l[-1]],14,-1)   # 오늘 포함 14일
    hx=np.r_[np.nan,hx[:-1]]; lx=np.r_[np.nan,lx[:-1]]; tp=(h+l+c)/3; mt=sma(tp,20); md=sma(np.abs(tp-mt),20)
    H14=np.maximum(hh(h,13,1),h); L14=np.minimum(hh(l,13,-1),l)
    X['rsi'][a:b]=rs; X['stoch'][a:b]=100*(c-L14)/np.maximum(H14-L14,e); X['cci'][a:b]=(tp-mt)/np.maximum(.015*np.nan_to_num(md,nan=1e9),e); X['pb'][a:b]=(c-(m20-2*sd))/np.maximum(4*sd,e); X['disp'][a:b]=c/m20; X['roc'][a:b]=c/lag(c,10)-1; X['macdh'][a:b]=(mc-sg)/c
    X['ma20'][a:b]=c/m20-1; X['ma60'][a:b]=c/m60-1; X['ma150'][a:b]=c/m150-1; X['ma200'][a:b]=c/m200-1; X['pos52'][a:b]=(c-np.minimum(l250,l))/np.maximum(np.maximum(h250,h)-np.minimum(l250,l),e); X['volr'][a:b]=vr
    tr=np.maximum(h,p)-np.minimum(l,p); X['atr'][a:b]=sma(tr/p,14); X['rng20'][a:b]=sma(tr/p,20); X['ret20'][a:b]=c/lag(c,20)-1; X['bb'][a:b]=4*sd/m20
np.savez_compressed('data/sig.npz',S=np.packbits(S,axis=1),U=U,F5=F[5].astype('float32'),F20=F[20].astype('float32'),F60=F[60].astype('float32')); np.savez_compressed('data/x.npz',**X); pickle.dump(PT,open('data/pat.pkl','wb')); json.dump(NM,open('data/names.json','w'),ensure_ascii=False)
print('신호',S.sum(0).tolist(),'대상 종목일',int(U.sum()))
