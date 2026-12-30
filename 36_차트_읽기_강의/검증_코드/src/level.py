"""지지·저항 거리별 시험: 이전 바닥(꼭지)에서 -8%~+8% 떨어진 가격에 처음 닿았을 때 5% 튈 확률. 바닥 자리에만 봉우리가 있어야 지지선이 특별하다"""
import numpy as np, pandas as pd, numba as nb, pickle, json
exec(open('src/evalsig.py').read().split("if __name__=='__main__':")[0].replace("print('기준',base)",""))
P=pd.read_parquet('data/panel.parquet'); O,H,L,C=[P[k].to_numpy() for k in('aO','aH','aL','aC')]; cd=P['Code'].to_numpy(); RC=P['Close'].to_numpy()
st=np.r_[0,np.flatnonzero(cd[1:]!=cd[:-1])+1]; en=np.r_[st[1:],len(cd)]; PT=pickle.load(open('data/pat.pkl','rb')); X=np.load('data/x.npz'); atr=X['atr']
@nb.njit(cache=True)
def run(h,l,c,pi,pv,pk,pc,u,t,t0,want,gr,mx,hor,win,minup):
    n=len(c); out=np.full((len(pi)*len(gr),4),-1.); m=0
    for a in range(len(pi)-1):
        if pk[a]!=want or t[pi[a]]<t0: continue
        p=pv[a]; q=pv[a+1]
        if (q/p-1 if want==-1 else p/q-1)<minup: continue
        i0=pc[a+1]
        if i0>=n-1 or not u[i0]: continue
        for g in range(len(gr)):
            lv=p*(1+gr[g]) if want==-1 else p*(1-gr[g])
            for i in range(i0,min(n,i0+mx)):
                hit=l[i]<=lv if want==-1 else h[i]>=lv
                if hit:
                    if i==i0: break      # 확정된 날 이미 지나친 가격은 뺀다
                    r=2
                    for j in range(i,min(n,i+hor)):
                        if want==-1: bad=l[j]<=lv*(1-win); good=(h[j]>=lv*(1+win)) and j>i
                        else: bad=h[j]>=lv*(1+win); good=(l[j]<=lv*(1-win)) and j>i
                        if bad and good: r=1 if ((c[j]>=lv) if want==-1 else (c[j]<=lv)) else 0; break
                        if bad: r=0; break
                        if good: r=1; break
                    if r==2 and i+hor>=n: break
                    out[m,0]=g; out[m,1]=r; out[m,2]=t[i]; out[m,3]=a; m+=1; break
    return out[:m]
gr=np.round(np.arange(-.08,.0801,.01),2); R={}
for nm,want in (('지지',-1),('저항',1)):
    A=[]
    for s,e in zip(st,en):
        if cd[s] not in PT: continue
        _,_,pi,pv,pk,pc=PT[cd[s]]; x=run(H[s:e],L[s:e],C[s:e],pi,pv,pk,pc,U[s:e],T[s:e],t0,want,gr,250,60,.05,.10); A.append(np.c_[x,np.full(len(x),s)])
    A=np.concatenate(A); d=pd.DataFrame(A,columns=['g','r','t','a','s']); d=d[d.r<2]
    # 같은 바닥에서 모든 거리에 닿은 경우만(표본이 같아야 공정하다)
    k=d.groupby(['s','a'])['g'].transform('count'); full=d[k==len(gr)]
    f1=d.groupby('g')['r'].agg(['mean','size']); f2=full.groupby('g')['r'].agg(['mean','size'])
    full=full.assign(m=ym[full['t'].astype(int)]); z=full.assign(c=(full.g==8)*1); near=full[full.g.isin([5,6,10,11])].groupby('m')['r'].mean(); at=full[full.g==8].groupby('m')['r'].mean(); dd=(at-near).dropna()
    R[nm]=dict(grid=(gr*100).round().tolist(),all=(f1['mean']*100).round(2).tolist(),n=f1['size'].tolist(),full=(f2['mean']*100).round(2).tolist(),nfull=int(f2['size'].iloc[0]),diff=float(dd.mean()*100),t=float(dd.mean()/(dd.std()/len(dd)**.5)))
    print(nm,'전체',list(zip(R[nm]['grid'],R[nm]['all'],R[nm]['n']))); print('   같은 표본',list(zip(R[nm]['grid'],R[nm]['full'])),R[nm]['nfull'],'이전 가격 − 2~3% 옆',round(R[nm]['diff'],2),'t',round(R[nm]['t'],2))
# 딱 떨어지는 가격: 만원·오만원 단위 앞뒤의 저가 분포(실제 가격)
lo=P['Low'].to_numpy(); q=U&(T>=t0)&(lo>=10000)&(lo<200000); x=lo[q]; step=np.where(x<50000,1000,np.where(x<100000,5000,10000)); 
frac=np.round((x%step)/step,3); R['딱떨어짐']=dict(low=float((frac==0).mean()*100)); hi=P['High'].to_numpy(); y=hi[q]; R['딱떨어짐']['high']=float(((y%step)==0).mean()*100)
tk=np.where(x<20000,10,np.where(x<50000,50,np.where(x<200000,100,500))); R['딱떨어짐']['기대']=float((tk/step).mean()*100); print('딱 떨어지는 가격',R['딱떨어짐'])
# 이중바닥 등: 목표가(모양 높이만큼)에 먼저 닿나, 모양이 깨지나. 비교: 같은 날 다른 종목에 같은 폭을 댄 것
rng=np.random.default_rng(7); EE={s:e for s,e in zip(st,en)}; idx=np.flatnonzero(U&(T>=t0)); byday=pd.Series(idx).groupby(T[idx]).apply(np.array); 
@nb.njit(cache=True)
def race(h,l,c,i,tg,sp,n,hz,up):
    for j in range(i,min(n,i+hz)):
        a=h[j]>=tg if up else l[j]<=tg; b=l[j]<=sp if up else h[j]>=sp
        if a and b: return 0
        if b: return 0
        if a: return 1
    return 2 if i+hz<=n else -1
def tgt(k,up,hz=60):
    a=[];b=[];hgt=[]
    for s in st:
        c0=cd[s]
        if c0 not in PT: continue
        inf,ii,*_=PT[c0]; e=EE[s]; col=NM.index(k)
        for v,i in zip(inf,ii):
            g=s+i
            if not (S[g,col] and U[g] and T[g]>=t0) or g+1>=e: continue
            if k.startswith('이중'): nl,ex=v[3],v[4]
            else:
                hd=(L[s+int(v[2])] if up else H[s+int(v[2])]); nl,ex=v[5],hd
            E0=O[g+1]; ht=abs(nl-ex)/nl; tg=nl*(1+ht) if up else nl*(1-ht); sp=(ex if k.startswith('이중') else (L[s+int(v[4])] if up else H[s+int(v[4])]))
            if (up and (E0>=tg or E0<=sp)) or (not up and (E0<=tg or E0>=sp)): continue
            r=race(H,L,C,g+1,tg,sp,e,hz,up); 
            if r>=0: a.append(r); hgt.append(ht)
            pool=byday.get(T[g]); 
            for w in rng.choice(pool,3):
                sw=st[np.searchsorted(st,w,side='right')-1]; ew=EE[sw]
                if w+1>=ew: continue
                r=race(H,L,C,w+1,O[w+1]*tg/E0,O[w+1]*sp/E0,ew,hz,up)
                if r>=0: b.append(r)
    a,b=np.array(a),np.array(b); f=lambda z:[float((z==1).mean()*100),float((z==0).mean()*100),float((z==2).mean()*100)]
    return dict(n=len(a),모양=f(a),아무종목=f(b),높이=float(np.median(hgt)*100))
R['목표']={k:tgt(k,up) for k,up in (('이중바닥 돌파',True),('역머리어깨 돌파',True),('이중천장 이탈',False),('머리어깨 이탈',False))}
for k,v in R['목표'].items(): print(k,v)
json.dump(R,open('out/level.json','w'),ensure_ascii=False,indent=1)
