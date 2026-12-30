"""신호별 성적: 같은 날 모든 대상 종목 평균과의 차이, 오른 비율, 월별 평균으로 본 t값, 앞뒤 기간"""
import numpy as np, pandas as pd, pickle, json
Z=np.load('data/sig.npz'); NM=json.load(open('data/names.json')); S=np.unpackbits(Z['S'],axis=1,count=len(NM)).astype(bool); U=Z['U']; D=pickle.load(open('data/meta.pkl','rb')); days=pd.DatetimeIndex(D['days'])
T=pd.read_parquet('data/panel.parquet',columns=['t'])['t'].to_numpy(); ND=len(days); t0=days.searchsorted(pd.Timestamp('2015-01-01'))
ym=np.array(days.year*12+days.month); yr=np.array(days.year)
def daymean(x,w):
    s=np.bincount(T[w],x[w],ND); n=np.bincount(T[w],minlength=ND); return np.where(n>0,s/np.maximum(n,1),np.nan)
R={}; base={}
for h in (5,20,60):
    f=Z[f'F{h}'].astype('float64'); w=U&np.isfinite(f)&(T>=t0); mu=daymean(f,w); up=daymean((f>0)*1.,w); ex=f-mu[T]; be=daymean((ex>0)*1.,w)
    R[h]=(f,w,ex,up,be); base[h]=dict(mean=float(f[w].mean()*100),up=float((f[w]>0).mean()*100),beat=float((ex[w]>0).mean()*100),med=float(np.median(ex[w])*100),n=int(w.sum()))
print('기준',base)
def tstat(ex,t,lag=1):
    m=pd.Series(ex).groupby(ym[t]).mean(); k=pd.Series(ex).groupby(ym[t]).size(); m=m[k>=3]; x=m.to_numpy()-0; n=len(x)
    if n<24: return np.nan,n
    e=x-x.mean(); v=(e@e)/n
    for j in range(1,lag+1): v+=2*(1-j/(lag+1))*(e[j:]@e[:-j])/n
    return x.mean()/np.sqrt(v/n),n
def ev(sel,h=20):
    f,w,ex,up,be=R[h]; q=sel&w; n=int(q.sum())
    if n<30: return None
    t=T[q]; e=ex[q]; a=yr[t]<=2020; ts,nm=tstat(e,t,1 if h<=20 else 3)
    return dict(n=n,ex=e.mean()*100,raw=f[q].mean()*100,up=(f[q]>0).mean()*100,upb=up[t].mean()*100,beat=(e>0).mean()*100,beatb=be[t].mean()*100,med=np.median(e)*100,t=ts,m=nm,e1=e[a].mean()*100,e2=e[~a].mean()*100,sd=f[q].std()*100)
if __name__=='__main__':
    O=[]
    for i,k in enumerate(NM):
        r={'신호':k}
        for h in (5,20,60):
            v=ev(S[:,i],h)
            if h==20: r.update({'횟수':v['n'],'20일차이':v['ex'],'오른비율':v['up'],'같은날':v['upb'],'이긴비율':v['beat'],'이긴기준':v['beatb'],'중앙값':v['med'],'t20':v['t'],'15~20':v['e1'],'21~26':v['e2'],'원수익':v['raw']})
            else: r[f'{h}일차이']=v['ex']; r[f't{h}']=v['t']
        O.append(r)
    o=pd.DataFrame(O); pd.set_option('display.width',250); print(o[['신호','횟수','5일차이','t5','20일차이','t20','60일차이','t60','오른비율','같은날','이긴비율','이긴기준','중앙값','15~20','21~26']].round(2).to_string(index=False))
    o.to_csv('out/signals.csv',index=False); json.dump(base,open('out/base.json','w'))
