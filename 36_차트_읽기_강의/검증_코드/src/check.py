"""검산: 원자료에서 판다스로 처음부터 다시 계산해 넘파이·넘바 결과와 맞춘다"""
import os; KRX=os.environ.get('KRX','krx').rstrip('/')   # 시세 저장소 두 개를 내려받은 폴더
import pandas as pd, numpy as np, json, pickle
Z=np.load('data/sig.npz'); NM=json.load(open('data/names.json')); S=np.unpackbits(Z['S'],axis=1,count=len(NM)).astype(bool); P=pd.read_parquet('data/panel.parquet'); D=pickle.load(open('data/meta.pkl','rb')); days=pd.DatetimeIndex(D['days']); X=np.load('data/x.npz')
codes=P.groupby('Code').size(); codes=codes[codes>1500].index.to_numpy(); rng=np.random.default_rng(1); pick=sorted(rng.choice(codes,150,replace=False))
raw=pd.concat([pd.read_parquet(f'{KRX}/marcap/data/marcap-{y}.parquet',columns=['Code','Close','Changes','Open','High','Low','Volume','Amount','Market','Date']) for y in range(2012,2027)]); raw=raw[raw.Code.isin(pick)&raw.Market.isin(['KOSPI','KOSDAQ','KOSDAQ GLOBAL'])].sort_values(['Code','Date'])
bad={}; tot={}; fr=[]
for c in pick:
    m=(P['Code']==c).to_numpy(); ix=np.flatnonzero(m); a=P.iloc[ix].reset_index(drop=True); a['Date']=days[a['t']]; r=raw[raw.Code==c].reset_index(drop=True); n=len(r); assert (a['Date'][:n]==r['Date']).all()
    f=(r['Close']/(r['Close']-r['Changes'])).cumprod(); f=f/f.iloc[-1]; v0=(r['Volume']>0)&(r['Open']>0); k=a['aC'][:n]/f; assert abs(k/k.iloc[-1]-1).max()<1e-9,c
    adj=f; q=adj/r['Close']; o=(r['Open']*q).where(v0,adj); h=(r['High']*q).where(v0,adj); l=(r['Low']*q).where(v0,adj); cl=adj; v=r['Volume'].astype(float)
    ma=lambda w:cl.rolling(w).mean(); sd=cl.rolling(20).std(ddof=0); dl=cl.diff(); u=dl.clip(lower=0); dn=-dl.clip(upper=0)
    def wil(x): 
        y=x.copy(); y.iloc[0]=np.nan; s=y.iloc[1:15].mean(); out=[np.nan]*14+[s]
        for z in y.iloc[15:]: s=(s*13+z)/14; out.append(s)
        return pd.Series(out)
    rsi=100*wil(u)/(wil(u)+wil(dn)); mc=cl.ewm(span=12,adjust=False).mean()-cl.ewm(span=26,adjust=False).mean(); sg=mc.ewm(span=9,adjust=False).mean(); pc=cl.shift(1).fillna(cl.iloc[0]); vr=v/v.rolling(20).mean().shift(1).clip(lower=1)
    G=1+1e-7; x=lambda p_,q_:(p_>q_*G)&(p_.shift(1)<=q_.shift(1)*G); y=lambda p_,q_:(p_-q_>1e-7*cl)&(p_.shift(1)-q_.shift(1)<=1e-7*cl.shift(1))
    T_={'골든크로스 20·60':x(ma(20),ma(60)),'데드크로스 20·60':x(ma(60),ma(20)),'RSI 30 아래':(rsi<30)&(rsi.shift(1)>=30),'MACD 상향 교차':y(mc,sg),'볼린저 위 돌파':(cl>(ma(20)+2*sd)*G)&(cl.shift(1)<=(ma(20)+2*sd).shift(1)*G),'거래량 5배 상승':(vr>=5)&(cl/pc-1>=.05),
        '장대양봉':(cl>o*G)&((cl-o)/o>=.07-1e-9)&((h-cl)<=.25*(cl-o)+1e-7*cl),'하락장악형':(cl.shift(1)>ma(20).shift(1))&(cl.shift(1)/cl.shift(11)-1>=.10)&(cl*G<o)&(cl.shift(1)>o.shift(1))&((cl.shift(1)-o.shift(1))/o.shift(1)>=.01-1e-9)&(o*G>=cl.shift(1))&(cl<=o.shift(1)*G)}
    hb=cl>h.shift(1).rolling(250).max()*G; last=-10**9; g=np.zeros(n,bool)
    for i in np.flatnonzero(hb.to_numpy()):
        if i-last>60: g[i]=True
        last=i
    T_['52주 신고가']=pd.Series(g)
    for kk,s in T_.items():
        s=s.fillna(False).to_numpy(bool)[250:]; w=S[ix[:n],NM.index(kk)][250:]; bad[kk]=bad.get(kk,0)+int((s!=w).sum()); tot[kk]=tot.get(kk,0)+int(s.sum())
    j=np.arange(n-21); fw=cl.to_numpy()[j+20]/o.to_numpy()[j+1]-1; w=Z['F20'][ix[:n]][j]; ok=np.isfinite(w); fr.append(np.abs(fw[ok]-w[ok]).max())
print('종목',len(pick),'신호 불일치',bad,'신호 수',tot,'20일 수익률 최대 차이',max(fr))
