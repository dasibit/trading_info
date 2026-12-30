"""지지선 시험, 변동폭과 방향의 지속성, 보조지표끼리의 상관, 골든크로스의 늦음, 돌파 되돌림, 갭 메움, 손절 폭, 가격·거래량 조합"""
import numpy as np, pandas as pd, numba as nb, pickle, json
exec(open('src/evalsig.py').read().split("if __name__=='__main__':")[0].replace("print('기준',base)",""))
P=pd.read_parquet('data/panel.parquet'); O,H,L,C=[P[k].to_numpy() for k in('aO','aH','aL','aC')]; V=P['Volume'].to_numpy(); hal=P['hal'].to_numpy(); cd=P['Code'].to_numpy()
st=np.r_[0,np.flatnonzero(cd[1:]!=cd[:-1])+1]; en=np.r_[st[1:],len(cd)]; X=np.load('data/x.npz'); X={k:X[k] for k in X.files}; PT=pickle.load(open('data/pat.pkl','rb')); W=U&(T>=t0); R0={}
rng=np.random.default_rng(20261230)
# 1) 지지선: 확정된 바닥 가격에 처음 다시 닿았을 때 5% 튀나 5% 깨지나. 비교: 같은 하락 길목의 아무 가격
@nb.njit(cache=True)
def touch(h,l,c,i0,p,mx,band,win,horizon):
    n=len(c)
    for i in range(i0,min(n,i0+mx)):
        if l[i]<=p*(1+band):
            if l[i]<p*(1-.05): return i,0,l[i]/p-1     # 하루에 뚫고 지나감 → 깨짐
            for j in range(i+1,min(n,i+1+horizon)):
                u=h[j]>=p*(1+win); d=l[j]<=p*(1-win)
                if u and d: return i,(1 if c[j]>=p else 0),0.
                if u: return i,1,0.
                if d: return i,0,0.
            if i+horizon<n: return i,2,0.
            return i,-1,0.
    return -1,-1,0.
def sup(kind):
    a=[];b=[]
    for s,e in zip(st,en):
        if cd[s] not in PT: continue
        _,_,pi,pv,pk,pc=PT[cd[s]]; h,l,c,t,u=H[s:e],L[s:e],C[s:e],T[s:e],U[s:e]
        if kind=='res': h2,l2,c2=1/l,1/h,1/c
        else: h2,l2,c2=h,l,c
        want=-1 if kind=='sup' else 1
        for m in range(len(pi)-1):
            if pk[m]!=want or not u[min(pc[m],len(u)-1)] or t[pi[m]]<t0: continue
            p=pv[m]; q=pv[m+1]
            if kind=='res': p,q=1/p,1/q
            if q/p-1<.10: continue
            i0=pc[m+1]     # 다음 꼭지가 확정된 날부터 지켜본다
            if i0>=len(c) or l2[pc[m]:i0+1].min()<=p*1.01: continue
            i,r,_=touch(h2,l2,c2,i0,p,250,.01,.05,40)
            if i>=0 and r>=0: a.append((t[i],r))
            # 가짜 가격: 바닥과 꼭지 사이(바닥+4% ~ 꼭지-6%)에서 무작위
            lo,hi=p*1.04,min(q*.94,c2[i0]*.985)
            if hi>lo:
                f=rng.uniform(lo,hi)
                if l2[i0]>f*1.01:
                    i,r,_=touch(h2,l2,c2,i0,f,250,.01,.05,40)
                    if i>=0 and r>=0: b.append((t[i],r))
    a,b=np.array(a),np.array(b); f=lambda z:(z[:,1]==1).sum()/((z[:,1]==1)|(z[:,1]==0)).sum()*100
    def se(z): 
        z=z[z[:,1]<2]; g=pd.Series((z[:,1]==1)*1.).groupby(ym[z[:,0]]); return g.mean()
    d=(se(a)-se(b)).dropna(); return dict(real=f(a),fake=f(b),n=len(a),nf=len(b),none=float((a[:,1]==2).mean()*100),t=float(d.mean()/(d.std()/len(d)**.5)),months=len(d))
R0['지지']=sup('sup'); R0['저항']=sup('res'); print('지지선',R0['지지']); print('저항선',R0['저항'])
# 2) 방향과 변동폭의 지속성(5분위가 다음 20일에도 같은 분위일 확률)
def pers(a,b,name):
    q=W&np.isfinite(a)&np.isfinite(b); d=pd.DataFrame({'t':T[q],'a':a[q],'b':b[q]}); d=d[d['t']%20==0]
    d['ra']=np.ceil(d.groupby('t')['a'].rank(pct=True)*5).clip(1,5); d['rb']=np.ceil(d.groupby('t')['b'].rank(pct=True)*5).clip(1,5)
    m=pd.crosstab(d['ra'],d['rb'],normalize='index')*100; r=dict(top=float(m.loc[5,5]),bot=float(m.loc[1,1]),corr=float(d.groupby('t')[['a','b']].corr(method='spearman').iloc[0::2,1].mean()),n=len(d)); print(name,r); return r,m.round(1).values.tolist()
def fwd(x,k): 
    r=np.full(len(x),np.nan)
    for s,e in zip(st,en):
        if e-s>k: r[s:e-k]=x[s+k:e]
    return r
R0['변동폭'],R0['변동폭표']=pers(X['rng20'],fwd(X['rng20'],20),'변동폭(20일 평균)'); R0['방향'],R0['방향표']=pers(X['ret20'],fwd(X['ret20'],20),'20일 수익률')
lv=np.log1p(np.where(hal,np.nan,V)); R0['거래대금'],_=pers(X['volr'],fwd(X['volr'],20),'거래량 배수')
pc=np.r_[np.nan,C[:-1]]; pc[st]=np.nan; r1=C/pc-1; r2=fwd(r1,1); q=W&np.isfinite(r1)&np.isfinite(r2)&(r2!=0)&(r1!=0)
R0['하루']=dict(up_up=float((r2[q&(r1>0)]>0).mean()*100),up_dn=float((r2[q&(r1<0)]>0).mean()*100),all=float((r2[q]>0).mean()*100),cs=float(pd.Series(r1[q]).corr(pd.Series(r2[q]),method='spearman')),ca=float(pd.Series(abs(r1[q])).corr(pd.Series(abs(r2[q])),method='spearman'))); print('하루',R0['하루'])
R0['양봉비율']=float((C[W]>O[W]).mean()*100); R0['음봉비율']=float((C[W]<O[W]).mean()*100); print('양봉',R0['양봉비율'],R0['음봉비율'])
# 3) 보조지표끼리의 상관
k=['rsi','stoch','cci','pb','disp','roc','macdh']; q=W&(T%5==0); Z2=pd.DataFrame({a:X[a][q] for a in k}).dropna(); co=Z2.rank().corr(); R0['지표상관']=co.round(2).values.tolist(); print(co.round(2))
# 4) 골든크로스가 났을 때 이미 얼마나 올랐나
g=np.flatnonzero(S[:,NM.index('골든크로스 20·60')]&W); up=[];lag=[]
for i in g:
    s=max(i-60,0); w=L[s:i+1]; j=int(w.argmin()); up.append(C[i]/w[j]-1); lag.append(len(w)-1-j)
R0['골든']=dict(med=float(np.median(up)*100),lag=float(np.median(lag)),n=len(up)); print('골든크로스',R0['골든'])
g=np.flatnonzero(S[:,NM.index('데드크로스 20·60')]&W); up=[];lag=[]
for i in g:
    s=max(i-60,0); w=H[s:i+1]; j=int(w.argmax()); up.append(C[i]/w[j]-1); lag.append(len(w)-1-j)
R0['데드']=dict(med=float(np.median(up)*100),lag=float(np.median(lag)),n=len(up)); print('데드크로스',R0['데드'])
# 5) 돌파 뒤 되돌림, 6) 갭 메움, 7) 손절 폭
@nb.njit(cache=True)
def roll20(h):
    r=np.full(len(h),np.nan)
    for i in range(20,len(h)): r[i]=h[i-20:i].max()
    return r
def back(name,lev):
    q=np.flatnonzero(S[:,NM.index(name)]&W); o={}
    for d in (1,3,5,10,20): o[d]=0
    n=0; endd={s:e for s,e in zip(st,en)}; sid=np.searchsorted(st,q,side='right')-1
    for i,k in zip(q,sid):
        if i+20>=en[k]: continue
        n+=1; b=C[i+1:i+21]<lev[i]; j=int(b.argmax()) if b.any() else 99
        for d in o: o[d]+=j<d
    return {**{str(d):v/n*100 for d,v in o.items()},'n':n}
h20=np.concatenate([roll20(H[s:e]) for s,e in zip(st,en)]); R0['돌파되돌림']=back('20일 신고가',h20); print('20일 돌파 뒤 돌파 가격 아래 종가',R0['돌파되돌림'])
@nb.njit(cache=True)
def r250(h):
    r=np.full(len(h),np.nan)
    for i in range(250,len(h)): r[i]=h[i-250:i].max()
    return r
h250=np.concatenate([r250(H[s:e]) for s,e in zip(st,en)]); R0['신고가되돌림']=back('52주 신고가',h250); print('52주 신고가 뒤',R0['신고가되돌림'])
pH=np.r_[np.nan,H[:-1]]; pH[st]=np.nan; pL=np.r_[np.nan,L[:-1]]; pL[st]=np.nan
def gap(up):
    q=np.flatnonzero(W&~hal&((O>pH*1.03) if up else (O<pL*.97))); sid=np.searchsorted(st,q,side='right')-1; o={1:0,5:0,20:0,60:0}; n=0
    for i,k in zip(q,sid):
        if i+60>=en[k]: continue
        n+=1; b=(L[i:i+60]<=pH[i]) if up else (H[i:i+60]>=pL[i]); j=int(b.argmax()) if b.any() else 999
        for d in o: o[d]+=j<d
    return {**{str(d):v/n*100 for d,v in o.items()},'n':n}
R0['갭상승']=gap(True); R0['갭하락']=gap(False); print('갭 상승 메움',R0['갭상승'],'갭 하락',R0['갭하락'])
q=np.flatnonzero(W&(T%5==0)&np.isfinite(X['atr'])); q=rng.choice(q,200000,replace=False); sid=np.searchsorted(st,q,side='right')-1; ok=q+11<en[sid]; q=q[ok]; mn=np.min(np.stack([L[q+j]/O[q+1] for j in range(1,11)]),0); at=X['atr'][q]
R0['손절']={str(k):float((mn<=1-k*at).mean()*100) for k in (.5,1,1.5,2,3)}; R0['손절고정']={str(k):float((mn<=1-k/100).mean()*100) for k in (3,5,7,10)}; R0['ATR중앙']=float(np.median(at)*100); print('10일 안에 손절선에 닿은 비율',R0['손절'],R0['손절고정'],'ATR 중앙값',R0['ATR중앙'])
# 8) 가격·거래량 네 조합
def smaA(x,n):
    r=pd.Series(x).groupby(cd).rolling(n).mean().to_numpy() if False else None
v5=np.full(len(V),np.nan); v60=v5.copy(); r5=v5.copy()
for s,e in zip(st,en):
    if e-s<70: continue
    c=np.cumsum(np.r_[0,V[s:e]]); v5[s+4:e]=(c[5:]-c[:-5])/5; v60[s+64:e]=((c[60:]-c[:-60])/60)[:-5]; r5[s+5:e]=C[s+5:e]/C[s:e-5]-1
vv=v5/np.maximum(v60,1); R0['네조합']={}
for n,q in {'가격↑ 거래량↑':(r5>=.05)&(vv>=2),'가격↑ 거래량↓':(r5>=.05)&(vv<=1),'가격↓ 거래량↑':(r5<=-.05)&(vv>=2),'가격↓ 거래량↓':(r5<=-.05)&(vv<=1)}.items():
    x=ev(q); R0['네조합'][n]={k:float(v) for k,v in x.items()}; print(n,{k:round(float(v),2) for k,v in x.items() if k in('n','ex','t','up','upb','beat','beatb','e1','e2')})
# 9) 신호 당일 종가에 샀다고 치면
c20=np.full(len(C),np.nan)
for s,e in zip(st,en):
    n=e-s; j=np.minimum(np.arange(n)+20,n-1); ok=(np.arange(n)+20<n)|(T[e-1]<ND-1); r=C[s:e][j]/C[s:e]-1; r[~ok]=np.nan; c20[s:e]=r
w=W&np.isfinite(c20); mu=daymean(c20,w); ex=c20-mu[T]; R0['당일종가']={k:[float(ex[w&S[:,i]].mean()*100),float(tstat(ex[w&S[:,i]],T[w&S[:,i]])[0])] for i,k in enumerate(NM)}; print('당일 종가 기준',{k:[round(z,2) for z in v] for k,v in R0['당일종가'].items()})
json.dump(R0,open('out/more.json','w'),ensure_ascii=False,indent=1)
