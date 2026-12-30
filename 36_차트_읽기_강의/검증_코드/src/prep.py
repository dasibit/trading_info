"""KRX 전 종목 일별 시세를 종목별 배열로 정리한다(수정주가 포함)
수정주가: 거래소가 발표한 전일 대비 등락(기준가격 대비)을 이어 붙인다. 액면분할·무상증자·권리락은 반영되고 현금배당은 반영되지 않는다."""
import os; KRX=os.environ.get('KRX','krx').rstrip('/')   # 시세 저장소 두 개를 내려받은 폴더
import pandas as pd, numpy as np, glob, pickle
K=KRX+'/'
if not os.path.isdir(K+'marcap/data'): raise SystemExit(f'시세 폴더가 없습니다: {K}marcap/data (README.md의 준비 순서를 보세요)')
os.makedirs('data',exist_ok=True); os.makedirs('out',exist_ok=True)
C=['Code','Name','Close','Changes','Volume','Amount','Open','High','Low','Marcap','Stocks','Market','Date']
Y=range(2012,2027)
L=[pd.read_parquet(K+f'marcap/data/marcap-{y}.parquet',columns=C) for y in Y]
last=max(d['Date'].max() for d in L); ex=[]
for f in sorted(glob.glob(K+'fdr_krx_data_cache/data/listing/krx/2026-12-*.csv')):
    dt=pd.Timestamp(f[-14:-4])
    if dt>last:
        d=pd.read_csv(f,dtype={'Code':str}); d['Date']=dt; ex.append(d); print('덧붙임',dt.date(),len(d),[c for c in C if c not in d.columns])
d=pd.concat(L+[e[C] for e in ex],ignore_index=True)
d=d[d['Market'].isin(['KOSPI','KOSDAQ','KOSDAQ GLOBAL'])]; d['Code']=d['Code'].astype(str)
nm=d.sort_values('Date').groupby('Code')['Name'].last()
bad=nm.index[nm.str.contains('스팩|기업인수목적|리츠|인프라투융자|맥쿼리인프라',regex=True)|(nm.index.str[-1]!='0')]
n0=d['Code'].nunique(); d=d[~d['Code'].isin(bad)].sort_values(['Code','Date'],ignore_index=True)
for c in ('Close','Changes','Volume','Amount','Open','High','Low','Marcap','Stocks'): d[c]=d[c].astype('float64')
base=d['Close']-d['Changes']; r=(d['Close']/base).where(base>0,1.0).fillna(1.0)
d['f']=r.groupby(d['Code']).cumprod()                       # 이어 붙인 지수
k=d.groupby('Code').tail(1).set_index('Code'); s=(k['Close']/k['f']); d['A']=d['f']*d['Code'].map(s)   # 마지막 날 가격에 맞춤
q=d['A']/d['Close']
hal=(d['Volume']<=0)|(d['Open']<=0)
for c in ('Open','High','Low'): d['a'+c[0]]=np.where(hal,d['A'],d[c]*q)
d['aC']=d['A']; d['hal']=hal
days=np.array(sorted(d['Date'].unique())); ix={t:i for i,t in enumerate(days)}; d['t']=d['Date'].map(ix).astype('int32')
d[['Code','t','aO','aH','aL','aC','Open','High','Low','Close','Volume','Amount','Marcap','Stocks','hal']].to_parquet('data/panel.parquet')
pickle.dump(dict(days=days,name=nm.to_dict(),mk=d.groupby('Code')['Market'].last().to_dict()),open('data/meta.pkl','wb'))
print('종목',n0,'→',d['Code'].nunique(),'행',len(d),days[0],days[-1],'거래정지 행',int(hal.sum()))
# 확인: 분할과 무상증자
for c,a,b in (('005930','2018-04-25','2018-05-09'),('247540','2022-06-22','2022-06-30')):
    x=d[(d.Code==c)&(d.Date>=a)&(d.Date<=b)][['Date','Close','Changes','aC','Volume']]; print(c); print(x.to_string(index=False))
