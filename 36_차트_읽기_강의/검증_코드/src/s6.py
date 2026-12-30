import os; KRX=os.environ.get('KRX','krx').rstrip('/')   # 시세 저장소 두 개를 내려받은 폴더
from lib import *
import json,glob
P6=PARTS[6]; sig=pd.read_csv(R+'out/signals.csv').set_index('신호'); RB=json.load(open(R+'out/robust.json'))
sg=lambda v,n=1:('+' if round(v,n)>0 else '−' if round(v,n)<0 else '')+f'{abs(v):.{n}f}'
CJ=json.load(open(R+'out/cond.json'))
def cond(block,row): v=CJ[block][row]; return v['ex'],int(v['n']),v['t']
# ── 시장
def ks():
    d=pd.concat([pd.read_csv(f,encoding='utf-8-sig') for f in sorted(glob.glob(KRX+'/fdr_krx_data_cache/data/index/year_ks11/*.csv'))]); d['Date']=pd.to_datetime(d['Date']); d=d.drop_duplicates('Date').set_index('Date').sort_index(); return d['Close']
c=ks(); m=c.rolling(200).mean(); KS=pd.DataFrame({'d':c.index,'o':c.values,'h':c.values,'l':c.values,'c':c.values,'v':1,'m200':m.values}); d=cut(KS,'2017-01-02','2026-12-29'); k=Chart(d,1000,690,vol=0,right=100,log=True,lo=1350,hi=10500); k.grid([1500,2500,4000,6000,9000],fmt=lambda p:f'{p:,.0f}').dates([(f'{y}-01-02',str(y) if y%2 else '') for y in range(2017,2027)])
lo=(d['c']<d['m200']).to_numpy(); i=0
while i<len(d):
    if lo[i]:
        j=i
        while j+1<len(d) and lo[j+1]: j+=1
        if j-i>=9: k.shade(i,j,'#DDE6F7')
        i=j
    i+=1
k.line(d['m200'],M200,5).line(d['c'],INK,3); k.lab(k.x0+16,k.top+16,'파란 칸: 200일선 아래에 있던 때','d')
up,dn=RB['코스피 200일선 위'],RB['코스피 200일선 아래']; B='큰 추세(150일선) × 시장(60일선)'; a1,b1=cond('20일 신고가 × '+B,'시장 위'),cond('20일 신고가 × '+B,'시장 아래'); a2,b2=cond('52주 신고가 × '+B,'시장 위'),cond('52주 신고가 × '+B,'시장 아래')
rows=[('3% 넘게 움직인 날',f'{up["big"]:.0f}%',f'{dn["big"]:.0f}%'),('연 변동성',f'{up["vol"]:.0f}%',f'{dn["vol"]:.0f}%'),('20일 고점 돌파 뒤',sg(a1[0]),sg(b1[0])),('52주 신고가 뒤',sg(a2[0]),sg(b2[0]))]
tb='<table style="font-size:27px"><tr><th style="width:44%">시장이 평균선</th><th style="text-align:right">위일 때</th><th style="text-align:right">아래일 때</th></tr>'+''.join(f'<tr><td>{x}</td><td style="text-align:right">{y}</td><td style="text-align:right">{z}</td></tr>' for x,y,z in rows)+'</table>'
slide('market',P6,'종목보다 시장을 먼저 본다','<div class="row" style="gap:52px;margin-top:30px">'+k.html('코스피 2017~2026년과 200일 이동평균선. 지수가 200일선 아래에 있던 때를 파랗게 칠했다')+f'<div class="stack" style="gap:30px;flex:1">{tb}<div><h3>시장이 약하면 돌파도 약하다</h3><p style="font-size:26px;margin-top:6px">시장이 평균선 아래에 있을 때 나온 돌파는 성적이 더 나빴습니다. 하루에 크게 출렁이는 날도 두 배 많습니다.</p></div><div class="key" style="font-size:28px">지수가 200일선 아래면 살 양을 줄이고, 확인을 하나 더 기다립니다.</div></div></div>',
 '위 두 줄은 코스피 1995년부터, 200일선. 아래 두 줄은 2015년부터, 60일선. 20일 뒤 평균과의 차이(%포인트). '+SRC,
 f'''종목 차트를 열기 전에 지수부터 봅니다. 보라색 선이 코스피의 200일 평균이고, 파란 칸은 지수가 그 아래에 있던 때입니다. 1995년부터 세어 보면 평균선 아래에 있을 때는 하루에 3% 넘게 움직인 날이 {dn["big"]:.0f}%로, 위에 있을 때의 두 배였습니다. 연평균 등락도 위에서 15%, 아래에서 2%로 달랐지만 이 차이는 우연일 수 있어서 표에는 넣지 않았습니다. 확실한 것은 출렁임입니다. 돌파 신호도 시장이 약할 때 더 자주 실패했습니다. 다만 시장이 좋을 때의 성적도 평균을 뚜렷이 이긴 것은 아닙니다. 참고로 2026년 12월 29일 코스피는 {c.iloc[-1]:,.0f}으로 200일선 {m.iloc[-1]:,.0f}보다 아래에 있습니다. 10월 13일부터 계속 아래입니다.''')
# ── 자리와 크기
G=[('장대양봉','장대양봉'),('거래량 5배 상승','거래량 5배로 늘며 상승'),('20일 신고가','20일 고점 돌파')]; Pz=['아래 3분의 1','가운데','위 3분의 1']; W,Hh=1110,640; a=t=''; y0,sc=150,126
for p in (0,-1,-2,-3): a+=f'<path d="M70 {y0-p*sc}H{W}" stroke="{INK if p==0 else "#E4E2D9"}" stroke-width="{3 if p==0 else 2}"/>'; t+=f'<p class="lab" style="left:0;top:{y0-p*sc-15}px;width:56px;text-align:right">{sg(p,0) if p else "0"}</p>'
for gi,(q,n) in enumerate(G):
    X=110+gi*340; t+=f'<p class="lab k" style="left:{X-30}px;top:14px;width:330px;text-align:center;font-size:26px">{n}</p>'
    for pi,pz in enumerate(Pz):
        v,nn,tt=cond(q+' × 1년 가격 범위에서의 자리',pz); x=X+pi*92; hgt=abs(v)*sc; strong=abs(tt)>=3; a+=f'<rect x="{x}" y="{y0 if v<0 else y0-hgt:.1f}" width="80" height="{hgt:.1f}" fill="{INK if strong else "#B9B7AC"}"/>'; t+=f'<p class="lab k" style="left:{x-4}px;top:{y0+hgt+8 if v<0 else y0-hgt-36:.0f}px;width:88px;text-align:center;font-size:26px">{sg(v)}</p><p class="lab" style="left:{x-6}px;top:{y0+3*sc+40}px;width:92px;text-align:center">{["아래","가운데","위"][pi]}</p>'
t+=f'<p class="lab" style="left:70px;top:{y0+3*sc+84}px;width:{W-70}px;text-align:center">지난 1년의 최저가와 최고가 사이에서 어디쯤 나온 신호인가</p>'
fig=f'<div class="fig" style="width:{W}px;height:{Hh}px;flex:none"><svg aria-label="세 신호를 1년 가격 범위에서의 자리로 나눠 본 20일 뒤 평균과의 차이. 아래와 가운데에서는 크게 뒤처졌고 위쪽에서는 평균과 비슷했다" style="position:absolute;left:0;top:0" width="{W}" height="{Hh}" viewBox="0 0 {W} {Hh}">{a}</svg>{t}</div>'
bg,sm=cond('거래량 5배 상승 × 회사 크기','시가총액 상위 200'),cond('거래량 5배 상승 × 회사 크기','나머지')
slide('context',P6,'같은 신호도 자리에 따라 뜻이 다르다','<div class="row" style="gap:52px;margin-top:26px">'+fig+f'<div class="stack" style="gap:28px;flex:1"><div style="display:flex;gap:16px;align-items:center"><div style="width:28px;height:28px;background:#16181D"></div><p style="font-size:25px">뚜렷함(t 3 이상)</p><div style="width:28px;height:28px;background:#B9B7AC"></div><p style="font-size:25px">우연일 수 있음</p></div><div><h3>바닥에서 터진 거래량</h3><p style="font-size:26px;margin-top:6px">큰손이 모으는 신호라고들 하지만, 아래와 가운데 자리에서 나온 신호가 가장 나빴습니다.</p></div><div><h3>작은 회사일수록 나빴다</h3><p style="font-size:26px;margin-top:6px">거래량 5배 상승 뒤의 차이는 시가총액 상위 200종목에서 {sg(bg[0])}, 나머지에서 {sg(sm[0])}%포인트였습니다.</p></div><div class="key" style="font-size:28px">캔들을 보기 전에 1년 범위에서 어디인지 먼저 적습니다.</div></div></div>',
 '막대는 신호 20일 뒤 같은 날 평균과의 차이(%포인트). '+SRC+', 작성자 계산',
 f'''같은 장대양봉이라도 어디서 나왔는지에 따라 결과가 다릅니다. 지난 1년의 최저가와 최고가 사이를 셋으로 나눠서 봤습니다. 위쪽 3분의 1에서 나온 신호는 평균과 큰 차이가 없습니다. 그런데 아래쪽과 가운데에서 나온 신호는 뚜렷하게 뒤처졌습니다. 바닥에서 거래량이 터지면 큰손이 모으고 있는 것이라는 말이 널리 퍼져 있는데, 전 종목 자료에서는 반대였습니다. 많이 내린 종목이 하루 크게 튀면, 물려 있던 사람들이 파는 기회로 쓰기 때문이라고 짐작합니다. 이것은 제 추측입니다. 회사 크기로 나누면 작은 회사일수록 더 나빴습니다. 그러니 신호를 보기 전에 자리부터 확인해야 합니다. 위쪽 자리라고 해서 평균을 이긴 것은 아니라는 점도 기억하세요.''')
# ── 읽는 순서표
sd=daily('005930'); r=sd.iloc[-1]; y=sd.iloc[-252:]; wk=weekly('005930'); ps=(r['c']-y['l'].min())/(y['h'].max()-y['l'].min()); vr=r['v']/sd['v'].iloc[-21:-1].mean(); sl=wk['m30'].iloc[-1]/wk['m30'].iloc[-6]-1; gap=round(2*r['atr']*r['c'],-2); st=r['c']-gap; q_=int(100000//gap); assert c.iloc[-1]<m.iloc[-1] and sl<-.01 and r['d']==pd.Timestamp('2026-12-29')
T=[('1','시장','코스피나 코스닥이 200일선 위인가','아래'),('2','주봉','30주선이 어느 쪽을 보나','아래로'),('3','추세','꼭지와 바닥이 함께 높아지나','둘 다 낮아짐'),('4','자리','1년 범위의 어디인가, 앞선 고점과 저점은',f'아래에서 {ps*100:.0f}%, 21만 500원과 16만 6,700원'),('5','캔들과 거래량','누가 급했나, 평소의 몇 배인가',f'짧은 양봉, {vr:.1f}배'),('6','변동폭','ATR이 몇 퍼센트인가',f'{r["atr"]*100:.1f}%'),('7','계획','어디서 틀렸다고 인정하나, 몇 주를 사나',f'산다면 나올 가격 {st:,.0f}원, {q_}주')]
slide('checklist',P6,'차트를 열면 이 일곱 줄부터 채운다','<table style="font-size:29px;margin-top:30px"><tr><th style="width:4%"></th><th style="width:16%">보는 것</th><th style="width:39%">묻는 말</th><th>채운 예: 삼성전자, 2026년 12월 29일</th></tr>'+''.join(f'<tr{" style=" + chr(34) + "background:#FFE14D" + chr(34) if n=="7" else ""}><td style="font-weight:700">{n}</td><td><b>{a_}</b></td><td>{b_}</td><td>{c_}</td></tr>' for n,a_,b_,c_ in T)+'</table><p style="margin-top:26px;font-size:28px">일곱 번째 줄을 채우지 못하면 사지 않습니다. 위 여섯 줄은 오를지 내릴지가 아니라 얼마나 조심할지를 정합니다.</p>',
 f'채우는 법을 보이는 예이며 매매 의견이 아닙니다. 1,000만원의 1%까지 잃는다고 보고 계산. '+SRC,
 f'''지금까지 배운 것을 표 한 장으로 옮겼습니다. 차트를 열 때마다 이 일곱 줄을 채우세요. 오른쪽은 삼성전자의 12월 29일 차트로 채워 본 예입니다. 시장은 200일선 아래, 30주선은 아래로, 꼭지와 바닥은 함께 낮아지는 중입니다. 12월 4일 꼭지가 21만 500원, 12월 16일 바닥이 16만 6,700원입니다. ATR은 {r["atr"]*100:.1f}%이니 두 배면 {gap:,.0f}원입니다. 한 번에 십만 원까지만 잃기로 하면 {q_}주입니다. 사라거나 사지 말라는 뜻이 아니라 채우는 방법을 보여 드리는 것입니다. 답은 짧아야 합니다. 누가 봐도 같은 답이 나오게 적고, 좋아 보인다 같은 말은 적지 않습니다. 앞의 여섯 줄은 오를지 내릴지를 알려 주지 않습니다. 얼마나 조심해야 하는지를 정하는 재료입니다. 이제 실제 차트 세 장으로 연습하겠습니다. 일곱 줄을 직접 채운 다음 답을 보세요.''')
# ── 연습 세 문제
def ex(code,name,t0,a,b,gr,ds,ds2,key,H=690,vw=1150,a2=None):
    tick=lambda p:round(p/(100 if p<200000 else 500 if p<500000 else 1000))*(100 if p<200000 else 500 if p<500000 else 1000)
    full=daily(code); j0=int(full['d'].searchsorted(pd.Timestamp(t0))); r=full.iloc[j0]; y=full.iloc[max(0,j0-251):j0+1]; pos=(r['c']-y['l'].min())/(y['h'].max()-y['l'].min()); vr=r['v']/full['v'].iloc[j0-20:j0].mean(); atr=r['atr']; w=weekly(code); wi=int(w['d'].searchsorted(pd.Timestamp(t0),side='right'))-1; sl=w['m30'][wi]/w['m30'][wi-5]-1; ki=int(c.index.searchsorted(pd.Timestamp(t0))); mk=c.iloc[ki]>m.iloc[ki]
    F=dict(pos=pos,vr=vr,atr=atr,sl=sl,mk=mk,close=r['c'],hi=y['h'].max(),lo=y['l'].min()); en=float(full['o'][j0+1]); st=float(tick(en-2*atr*r['c'])); F.update(entry=en,stop=st); hit=next((i for i in range(j0+1,len(full)) if full['l'][i]<=st),None); F['hit']=None if hit is None else (full['d'][hit],min(st,float(full['o'][hit]))); F['c20']=float(full['c'][j0+20])
    q=cut(full,a,t0); k=Chart(q,vw,H,vol=.16,right=110); k.grid(gr).dates(ds).candles().line(q['m20'],M20,4).line(q['m60'],M60,4).line(q['m200'],M200,4).volume(); k.hline(float(r['c']),INK,2,'4 6')
    z=cut(full,a2 or a,b); g=Chart(z,vw,H,vol=.16,right=110); j=g.i(t0); g.shade(j+1,len(z)-1).grid(ds2[0]).dates(ds2[1]).candles().volume(); return F,k,g,z,j
fx=lambda F:'<table style="font-size:27px">'+''.join(f'<tr><td style="width:46%">{x}</td><td><b>{y}</b></td></tr>' for x,y in (('시장(코스피)','200일선 '+('위' if F['mk'] else '아래')),('주봉 30주선','위로' if F['sl']>.01 else '아래로' if F['sl']<-.01 else '평평'),('1년 범위의 자리',f'아래에서 {F["pos"]*100:.0f}%'),('거래량',f'20일 평균의 {F["vr"]:.1f}배'),('ATR',f'{F["atr"]*100:.1f}%'),('종가',f'{F["close"]:,.0f}원')))+'</table>'
ask=lambda x:f'<div class="card" style="gap:12px;padding:28px 30px"><h3>직접 적어 보세요</h3>'+''.join(f'<p style="font-size:27px;color:#16181D">{i+1}. {v}</p>' for i,v in enumerate(x))+'</div>'
NT='정답은 다음 장에 있습니다. '; pct=lambda a,b:(a/b-1)*100
# 1번
F,k,g,z,j=ex('267260','HD현대일렉트릭','2024-01-08','2023-06-01','2024-04-12',[50000,60000,70000,80000,90000],[('2023-06-01','6월'),('2023-08-01','8월'),('2023-10-04','10월'),('2023-12-01','12월')],([100000,150000,200000,250000],[('2023-10-04','10월'),('2023-12-01','12월'),('2024-02-01','2월'),('2024-04-01','4월')]),'q1',a2='2023-09-01'); F1=F
slide('q1',P6,'연습 1. 한 달 넘게 막혔던 고점을 넘었다','<div class="row" style="gap:56px;margin-top:30px">'+k.html('HD현대일렉트릭 2023년 6월~2024년 1월 8일 일봉. 마지막 날 앞선 고점을 넘었다')+f'<div class="stack" style="gap:30px;flex:1">{fx(F)}{ask(["추세는 어느 쪽인가","앞선 고점과 저점은 얼마인가","내일 산다면 어디서 나올까"])}</div></div>',
 'HD현대일렉트릭 일봉, 2023년 6월 1일~2024년 1월 8일. 주황 20일선, 초록 60일선, 보라 200일선. '+SRC,
 f'''첫 번째 연습입니다. 2024년 1월 8일까지의 HD현대일렉트릭입니다. 오른쪽 표에 시장, 주봉, 자리, 거래량, 변동폭을 미리 적어 두었습니다. 여러분은 세 가지만 채우면 됩니다. 추세가 어느 쪽인지, 앞선 고점과 저점이 얼마인지, 그리고 내일 아침에 산다면 어디까지 내리면 틀렸다고 인정할지입니다. 3분 드리겠습니다. 종목 이름을 안다고 결과를 떠올리지 말고, 그날까지의 그림만 보고 적어 보세요.''')
assert F['hit'] is None or F['hit'][0]>pd.Timestamp('2024-04-12'); en,st=F['entry'],F['stop']; mn=float(z['l'][j+1:].min()); g.hline(st,DN,4,'10 7',a=j+1); g.dot(j+1,en,10); g.lab(g.x(j+1)-14,g.y(en)-46,f'산 가격 {en:,.0f}','k','e'); g.lab(g.x1-6,g.y(st)+8,f'나올 가격 {st:,.0f}','d','e'); hi=float(z['h'].max()); g.at(int(z['h'].argmax()),hi,f'최고 +{pct(hi,en):.0f}%','u',dx=-20,dy=0,an='e')
slide('a1',P6,'답 1. 나올 가격을 건드리지 않고 올랐다','<div class="row" style="gap:56px;margin-top:30px">'+g.html('HD현대일렉트릭 2023년 6월~2024년 4월 12일 일봉. 산 뒤 나올 가격까지 내려오지 않고 크게 올랐다')+items([(1,'추세',f'11월 30일 고점 90,800원을 넘었고 12월 저점 78,800원은 10월 저점보다 높습니다. 고점과 저점이 함께 높아졌습니다.'),(2,'나올 가격',f'ATR {F["atr"]*100:.1f}%의 두 배를 뺀 {st:,.0f}원. 산 가격에서 {abs(pct(st,en)):.0f}% 아래입니다.'),(3,'결과',f'가장 많이 내렸을 때가 {mn:,.0f}원이라 걸리지 않았습니다. 20일 뒤 {sg(pct(F["c20"],en),0)}%, 석 달 뒤에는 세 배 가까이 됐습니다.'),(4,'배울 것','맞혀서 번 것이 아닙니다. 틀리지 않은 동안 들고 있었을 뿐입니다.')],gap=26)+'</div>',
 '다음 날 시가에 샀다고 친 계산. 비용 제외. '+SRC,
 f'''교과서처럼 풀린 경우입니다. 다음 날 아침 {en:,.0f}원에 샀다고 치고, ATR의 두 배만큼 아래인 {st:,.0f}원을 나올 가격으로 정했습니다. 사흘 뒤 {mn:,.0f}원까지 내려왔지만 걸리지 않았고, 4월 12일에는 {hi:,.0f}원까지 올랐습니다. 여기서 배울 것은 돌파가 좋은 신호라는 것이 아닙니다. 23쪽에서 본 것처럼 돌파한 종목 셋 중 둘은 열흘 안에 되돌아옵니다. 이 거래가 잘된 까닭은 나올 가격까지 내려오지 않는 동안 팔지 않았기 때문입니다. 20일 뒤에는 겨우 {pct(F["c20"],en):.0f}% 올라 있었고, 진짜 상승은 그 뒤에 왔습니다.''')
# 2번
F,k,g,z,j=ex('003550','LG','2020-02-12','2019-06-03','2020-03-31',[65000,70000,75000],[('2019-07-01','7월'),('2019-09-02','9월'),('2019-11-01','11월'),('2020-01-02','1월')],([45000,55000,65000,75000],[('2019-10-01','10월'),('2019-12-02','12월'),('2020-02-03','2월'),('2020-03-02','3월')]),'q2',a2='2019-10-01'); F2=F
slide('q2',P6,'연습 2. 이번에는 두 달 막혔던 고점을 넘었다','<div class="row" style="gap:56px;margin-top:30px">'+k.html('LG 2019년 6월~2020년 2월 12일 일봉. 마지막 날 앞선 고점을 넘었다')+f'<div class="stack" style="gap:30px;flex:1">{fx(F)}{ask(["추세는 어느 쪽인가","1번 문제와 무엇이 다른가","내일 산다면 어디서 나올까"])}</div></div>',
 'LG 일봉(수정주가), 2019년 6월 3일~2020년 2월 12일. 주황 20일선, 초록 60일선, 보라 200일선. '+SRC,
 f'''두 번째 연습입니다. 2020년 2월 12일의 LG입니다. 1번처럼 한동안 막혀 있던 고점을 넘었습니다. 이번에는 두 달 만입니다. 거래량은 평소의 {F["vr"]:.1f}배로 1번보다 오히려 많습니다. 시장도 200일선 위에 있습니다. 표만 보면 1번과 거의 같습니다. 이번에는 1번과 무엇이 다른지도 적어 보세요. 그리고 똑같이 나올 가격을 정해 보세요. 3분 드리겠습니다. 가격은 2021년 회사 분할을 반영해 고친 수정주가라서 당시 화면의 숫자와 조금 다릅니다.''')
en,st=F['entry'],F['stop']; hd,hp=F['hit']; hi_=g.i(hd); mn=float(z['l'][j+1:].min()); mi=int(z['l'][j+1:].idxmin()); g.hline(st,DN,4,'10 7',a=j+1); g.dot(j+1,en,10); g.lab(g.x(j+1)+16,g.y(en)-34,f'산 가격 {en:,.0f}','k'); g.ring(hi_,hp,20,DN); g.lab(g.x1-4,g.y(st)-36,f'나올 가격 {st:,.0f}','d','e'); g.at(mi,mn,f'최저 {pct(mn,en):.0f}%'.replace('-','−'),'d',dx=-20,dy=-20,an='e')
slide('a2',P6,'답 2. 같은 돌파가 이레 만에 틀렸다','<div class="row" style="gap:56px;margin-top:30px">'+g.html('LG 2019년 6월~2020년 3월 일봉. 산 뒤 곧 나올 가격에 닿았고 그 뒤 코로나 급락으로 크게 내렸다')+items([(1,'추세','10월 저점 뒤로 저점이 높아지는 중이었습니다. 다만 30주선은 평평했고, 1번은 위로 가고 있었습니다.'),(2,'나올 가격',f'ATR {F["atr"]*100:.1f}%의 두 배를 뺀 {st:,.0f}원.'),(3,'결과',f'{hd.month}월 {hd.day}일에 닿아 {sg(pct(hp,en))}%에서 끝납니다. 그대로 뒀다면 3월 19일에는 {sg(pct(mn,en),0)}%였습니다.'),(4,'배울 것','그림만으로 1번과 2번을 가를 수 없습니다. 결과를 가른 것은 나올 가격입니다.')],gap=26)+'</div>',
 '다음 날 시가에 샀다고 친 계산. 비용 제외. '+SRC,
 f'''같은 돌파인데 이번에는 일곱 거래일 만에 나올 가격에 닿았습니다. {hd.month}월 {hd.day}일 {hp:,.0f}원에 팔았다면 손실은 {abs(pct(hp,en)):.1f}%입니다. 그 뒤 코로나 급락이 와서 3월 19일에는 산 가격보다 {abs(pct(mn,en)):.0f}% 아래까지 내려갔습니다. 1번과 2번을 가르는 차이로 30주선의 기울기를 들 수 있지만, 저는 결과를 알고 나서 찾은 차이라고 솔직하게 말씀드리겠습니다. 실제로 전 종목을 세어 보면 돌파한 종목 셋 중 둘은 열흘 안에 되돌아옵니다. 중요한 것은 틀렸을 때 6%에서 끝낼 수 있었느냐입니다. 1번에서 두 배 넘게 벌고 2번에서 6%를 잃는 식이면, 여러 번 틀려도 살아남습니다.'''.replace('두 배 넘게 벌고','크게 벌고'))
# 3번
F,k,g,z,j=ex('051900','LG생활건강','2021-12-30','2021-03-02','2022-03-15',[1200000,1400000,1600000],[('2021-04-01','4월'),('2021-06-01','6월'),('2021-08-02','8월'),('2021-10-01','10월'),('2021-12-01','12월')],([900000,1100000,1300000,1500000],[('2021-08-02','8월'),('2021-10-01','10월'),('2021-12-01','12월'),('2022-02-03','2월')]),'q3',a2='2021-08-02'); F3=F; low=float(z['l'][:j+1].min())
k.band(low*.99,low*1.02,'#CFE0D6',.95,a=k.i('2021-11-15'))
slide('q3',P6,'연습 3. 40% 가까이 내려 지지선 근처에 왔다','<div class="row" style="gap:56px;margin-top:30px">'+k.html('LG생활건강 2021년 3월~12월 30일 일봉. 여름부터 내려와 11월 말 저점 근처에 있다')+f'<div class="stack" style="gap:30px;flex:1">{fx(F)}{ask(["1번에서 3번 줄까지의 답은 어떤가","출렁임이 작은 것은 좋은 일인가","내일 산다면 어디서 나올까"])}</div></div>',
 'LG생활건강 일봉, 2021년 3월 2일~12월 30일. 연한 초록 띠는 11월 30일 저점 자리. '+SRC,
 f'''세 번째 연습입니다. 2021년 말의 LG생활건강입니다. 여름 고점에서 {abs(pct(F["close"],F["hi"])):.0f}% 내려왔고, 한 달 전에 멈췄던 가격 바로 위에 있습니다. 초록 띠가 그 자리입니다. 많이 내렸고 지지선 근처이고 하루 출렁임도 {F["atr"]*100:.1f}%로 작아졌습니다. 싸 보이고 조용해 보입니다. 이번에는 일곱 줄을 처음부터 순서대로 채워 보세요. 첫째 줄과 둘째 줄의 답이 무엇인지 꼭 확인하세요. 3분 드리겠습니다.''')
en,st=F['entry'],F['stop']; hd,hp=F['hit']; hi_=g.i(hd); gi=g.i('2022-01-10'); g.hline(st,DN,4,'10 7',a=j+1); g.dot(j+1,en,10); g.lab(g.x(j+1)+4,g.y(en)-46,f'산 가격 {en:,.0f}','k'); g.ring(hi_,hp,20,DN); g.lab(g.x1-4,g.y(st)-36,f'나올 가격 {st:,.0f}','d','e'); day=pct(z['c'][gi],z['c'][gi-1]); g.lab(g.x(gi)-16,g.y(955000)-14,f'1월 10일 하루 {day:.1f}%'.replace('-','−'),'d','e'); mn=float(z['l'][j+1:].min())
slide('a3',P6,'답 3. 싸고 조용해 보여도 순서를 지키면 걸러진다','<div class="row" style="gap:56px;margin-top:30px">'+g.html('LG생활건강 2021년 3월~2022년 3월 일봉. 1월 5일 나올 가격에 닿았고 1월 10일 하루에 13% 넘게 내렸다')+items([(1,'위 세 줄이 모두 아니오','시장은 200일선 아래, 30주선은 아래로, 고점과 저점은 낮아지는 중이었습니다.'),(2,'나올 가격',f'ATR {F["atr"]*100:.1f}%의 두 배를 뺀 {st:,.0f}원. {hd.month}월 {hd.day}일에 닿아 {sg(pct(hp,en))}%에서 끝납니다.'),(3,'닷새 뒤',f'증권사들이 실적 기대를 낮춘 날 하루 {day:.1f}%. 지지선 아래에서 시작해 버렸습니다.'.replace('-','−')),(4,'배울 것','변동폭이 작으면 많이 사게 됩니다. 실적 발표처럼 갭이 날 수 있는 날 앞에서는 양을 더 줄입니다.')],gap=22)+'</div>',
 '다음 날 시가에 샀다고 친 계산. 비용 제외. '+SRC+', 이코노미스트(2022.1.17)',
 f'''세 번째는 순서의 힘을 보여 주는 문제입니다. 자리와 캔들만 보면 싸고 조용해 보입니다. 하지만 표의 첫 세 줄, 시장과 주봉과 추세가 모두 아래를 가리킵니다. 그래도 샀다면 {hd.month}월 {hd.day}일에 {hp:,.0f}원에서 {abs(pct(hp,en)):.1f}% 손실로 끝났습니다. 진짜 위험은 그 닷새 뒤에 왔습니다. 1월 10일 장이 열리기 전에 여러 증권사가 4분기 실적이 기대에 못 미친다며 목표 주가를 낮췄고, 주가는 지지선 아래에서 시작해 하루에 {abs(day):.1f}% 내렸습니다. 지지선 바로 아래에 손절을 걸어 둔 사람도 그 가격에 팔지 못했을 것입니다. 이런 갭은 차트로 알 수 없습니다. 그래서 살 양을 정할 때 최근 변동폭만 믿으면 안 됩니다. 참고로 회사가 일부 증권사에 실적 내용을 미리 알렸다는 보도가 나왔고 거래소가 확인에 나섰습니다.''')
for n,F in (('1',F1),('2',F2),('3',F3)): print(n,{a:(round(b,3) if isinstance(b,float) else b) for a,b in F.items()})
