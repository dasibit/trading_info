"""같은 신호를 자리, 추세, 시장, 회사 크기로 나눠 본다. 그리고 신호 계산을 판다스로 따로 다시 해 맞춰 본다"""
import os; KRX=os.environ.get('KRX','krx').rstrip('/')   # 시세 저장소 두 개를 내려받은 폴더
import numpy as np, pandas as pd, sys
sys.argv=['x']; exec(open('src/evalsig.py').read().split("if __name__=='__main__':")[0])
X=np.load('data/x.npz'); P=pd.read_parquet('data/panel.parquet',columns=['Code','Marcap','aC','aO','aH','aL','Volume','Amount','Close','hal']); mk=P['Code'].map(D['mk']).to_numpy()
# 시장 지수
def idx(k):
    import glob
    L=[pd.read_csv(f,encoding='utf-8-sig') for f in sorted(glob.glob(f'{KRX}/fdr_krx_data_cache/data/index/year_{k}/*.csv'))]+[pd.read_csv(f,encoding='utf-8-sig') for f in sorted(glob.glob(f'{KRX}/fdr_krx_data_cache/data/index/{k}/2026-1*.csv'))]
    d=pd.concat(L); d['Date']=pd.to_datetime(d['Date']); return d.drop_duplicates('Date',keep='last').set_index('Date')['Close'].sort_index()
KS,KQ=idx('ks11'),idx('kq11'); 
def above(s,n): m=s.rolling(n).mean(); return (s>m).reindex(days).ffill().fillna(False).to_numpy(bool)
a60={'KOSPI':above(KS,60),'KOSDAQ':above(KQ,60)}; isq=np.array([str(m).startswith('KOSDAQ') for m in mk]); mup=np.where(isq,a60['KOSDAQ'][T],a60['KOSPI'][T])
rank=pd.Series(P['Marcap'].to_numpy()).groupby(T).rank(ascending=False).to_numpy(); big=rank<=200
i=lambda k:S[:,NM.index(k)]; pos=X['pos52']; m150=X['ma150']
OUT={}
def show(t,L):
    print('■',t); OUT[t]={}
    for n,q in L:
        v=ev(q); w=ev(q,60)
        if v: OUT[t][n]={k:None if v[k]!=v[k] else float(v[k]) for k in ('n','ex','t','up','upb')}
        print(f"   {n:<34} {v['n']:>7,} 20일 {v['ex']:+.2f} (t {v['t']:+.1f}) 오른 {v['up']:.1f} 같은날 {v['upb']:.1f} 이긴 {v['beat']:.1f}/{v['beatb']:.1f} 앞 {v['e1']:+.2f} 뒤 {v['e2']:+.2f} | 60일 {w['ex']:+.2f} (t {w['t']:+.1f})" if v else f'   {n} 표본 부족')
for k in ('장대양봉','망치형','상승장악형','20일 신고가','거래량 5배 상승','RSI 30 아래'):
    q=i(k); show(k+' × 1년 가격 범위에서의 자리',[('아래 3분의 1',q&(pos<1/3)),('가운데',q&(pos>=1/3)&(pos<2/3)),('위 3분의 1',q&(pos>=2/3))])
for k in ('20일 신고가','52주 신고가','이중바닥 돌파','골든크로스 20·60','좁은 박스 돌파'):
    q=i(k); show(k+' × 큰 추세(150일선) × 시장(60일선)',[('150일선 위',q&(m150>0)),('150일선 아래',q&(m150<=0)),('시장 위',q&mup),('시장 아래',q&~mup),('둘 다 위',q&mup&(m150>0)),('둘 다 아래',q&~mup&(m150<=0))])
for k in ('장대양봉','52주 신고가','52주 신고가+거래량 3배','거래량 5배 상승','20일 신고가','골든크로스 20·60','RSI 30 아래','정배열 완성'):
    q=i(k); show(k+' × 회사 크기',[('시가총액 상위 200',q&big),('나머지',q&~big)])
show('상태',[('200일선 위',X['ma200']>0),('200일선 아래',X['ma200']<=0),('52주 고점 5% 이내',(pos>.95)),('시장 위',mup),('시장 아래',~mup)])
import json; json.dump(OUT,open('out/cond.json','w'),ensure_ascii=False,indent=1)
