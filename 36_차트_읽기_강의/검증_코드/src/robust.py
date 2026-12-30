"""지지선 시험을 조건을 바꿔 가며 다시 하고, 딱 떨어지는 가격과 200일선의 위험 차이를 잰다"""
import os; KRX=os.environ.get('KRX','krx').rstrip('/')   # 시세 저장소 두 개를 내려받은 폴더
import numpy as np, pandas as pd, numba as nb, pickle, json, re
s0=open('src/level.py').read(); exec(s0[:s0.index("gr=np.round(np.arange")].replace("cache=True","cache=False")); gr=np.round(np.arange(-.08,.0801,.02),2); R={}
src=open('src/signals.py').read(); a=src.index('@nb.njit(cache=True)\ndef zig('); b=src.index("NM=['장대양봉'"); exec(src[a:b].replace("cache=True","cache=False"))
MC=P['Marcap'].to_numpy(); rk=pd.Series(MC).groupby(T).rank(ascending=False).to_numpy()
def curve(name,want,win=.05,minup=.10,R0=.07,big=False,multi=False):
    A=[]
    for s,e in zip(st,en):
        if cd[s] not in PT: continue
        if R0==.07: _,_,pi,pv,pk,pc=PT[cd[s]]
        else: *_,pi,pv,pk,pc=zig(O[s:e],H[s:e],L[s:e],C[s:e],R0)
        if len(pi)<5: continue
        u=U[s:e]&(rk[s:e]<=200) if big else U[s:e]
        if multi:   # 앞서 250일 안에 같은 가격(±2%)에서 한 번 더 멈춘 바닥(꼭지)만
            keep=np.array([pk[k]==want and any(pk[j]==want and pi[k]-pi[j]<=250 and abs(pv[j]/pv[k]-1)<=.02 for j in range(max(0,k-12),k-1)) for k in range(len(pi))]); q=pk.copy(); q[(pk==want)&~keep]=9
        else: q=pk
        x=run(H[s:e],L[s:e],C[s:e],pi,pv,q,pc,u,T[s:e],t0,want,gr,250,60,win,minup); A.append(np.c_[x,np.full(len(x),s)])
    d=pd.DataFrame(np.concatenate(A),columns=['g','r','t','a','s']); d=d[d.r<2]; f=d.groupby('g')['r'].agg(['mean','size'])
    d['m']=ym[d['t'].astype(int)]; at=d[d.g==4].groupby('m')['r'].mean(); nb_=d[d.g.isin([2,6])].groupby('m')['r'].mean(); dd=(at-nb_).dropna(); t=dd.mean()/(dd.std()/len(dd)**.5)
    R[name]=dict(y=(f['mean']*100).round(1).tolist(),n=int(f['size'].iloc[4]),diff=float(dd.mean()*100),t=float(t)); print(f'{name:<34}',R[name]['y'],'n',R[name]['n'],'자리−4% 옆',round(R[name]['diff'],2),'t',round(R[name]['t'],1))
print('거리(%)',(gr*100).round().tolist())
for w,n in ((-1,'지지'),(1,'저항')):
    curve(n+' 기본',w); curve(n+' 폭 3%',w,win=.03); curve(n+' 폭 10%',w,win=.10); curve(n+' 큰 바닥(15% 되돌림)',w,R0=.15,minup=.2); curve(n+' 시총 상위 200',w,big=True); curve(n+' 두 번 이상 멈춘 가격',w,multi=True)
# 딱 떨어지는 가격: 2023년 2월 이후(호가 단위가 같아진 뒤). 딱 떨어지는 가격과 바로 옆 다섯 칸씩을 견준다
q=U&(T>=days.searchsorted(pd.Timestamp('2023-02-01')))
def rnd(x,lo,hi,tk,step):
    z=x[q&(x>=lo)&(x<hi)]; k=np.round((z%step)/tk).astype(int); n=int(step/tk); c=np.bincount(k%n,minlength=n); return c[0]/np.mean([c[j%n] for j in (-5,-4,-3,-2,-1,1,2,3,4,5)]),int(c[0])
for nm,x in (('저가',P['Low'].to_numpy()),('고가',P['High'].to_numpy()),('종가',P['Close'].to_numpy())):
    R['단위 '+nm]={k:[float(v[0]),v[1]] for k,v in {'1만원대 1000원 단위':rnd(x,1e4,2e4,10,1000),'2~5만원 1000원 단위':rnd(x,2e4,5e4,50,1000),'2~5만원 5000원 단위':rnd(x,2e4,5e4,50,5000),'5~20만원 1만원 단위':rnd(x,5e4,2e5,100,10000)}.items()}; print(nm,{k:round(v[0],2) for k,v in R['단위 '+nm].items()})
# 200일선 위아래의 위험
mn=np.full(len(C),np.nan)
for s,e in zip(st,en):
    if e-s<330: continue
    l=pd.Series(L[s:e]); m=l[::-1].rolling(60).min()[::-1].shift(-1).to_numpy(); o=np.r_[O[s+1:e],np.nan]; mn[s:e]=m/o-1
w=U&(T>=t0)&np.isfinite(mn); m2=X['ma200']; f=lambda q:float((mn[w&q]<=-.2).mean()*100); R['20%하락']={'200일선 위':f(m2>0),'200일선 아래':f(m2<=0),'전체':f(m2>-9)}
qt=pd.Series(X['rng20'][w]).groupby(T[w]).rank(pct=True).to_numpy(); z=np.full(len(C),np.nan); z[w]=qt; R['20%하락 변동폭']=[f((z>a/5)&(z<=(a+1)/5)) for a in range(5)]; print('60일 안에 20% 넘게 빠질 확률',R['20%하락'],'변동폭 5분위',[round(v,1) for v in R['20%하락 변동폭']])
import glob
d=pd.concat([pd.read_csv(f,encoding='utf-8-sig') for f in sorted(glob.glob(KRX+'/fdr_krx_data_cache/data/index/year_ks11/*.csv'))]); d['Date']=pd.to_datetime(d['Date']); d=d.drop_duplicates('Date').set_index('Date').sort_index(); c=d['Close']; 
g=pd.read_csv(KRX+'/fdr_krx_data_cache/data/index/ks11/2026-12-29.csv',encoding='utf-8-sig'); 
if pd.Timestamp('2026-12-29') not in c.index: c.loc[pd.Timestamp('2026-12-29')]=float(g['Close'].iloc[-1])
c=c.sort_index(); r=c.pct_change(); up=(c>c.rolling(200).mean()).shift(1); k=c.rolling(200).mean().shift(1).notna()
for n,q in (('위',up==True),('아래',up==False)):
    x=r[q&k]; R['코스피 200일선 '+n]=dict(days=len(x),vol=float(x.std()*np.sqrt(250)*100),mean=float(x.mean()*250*100),big=float((x.abs()>=.03).mean()*100),dn=float((x<=-.03).mean()*100)); print('코스피 200일선',n,R['코스피 200일선 '+n])
print(c.index[0],c.index[-1],c.iloc[-1],'최고',c.idxmax(),c.max())
json.dump(R,open('out/robust.json','w'),ensure_ascii=False,indent=1)
