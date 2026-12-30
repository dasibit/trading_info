from lib import *
import json
A,B=PARTS[0],PARTS[1]
# ── 먼저 결론
c=lambda big,h,t:f'<div class="card" style="flex:1;gap:18px;padding:40px 36px;min-height:530px"><p class="big" style="font-size:136px">{big}</p><h3 style="font-size:36px;margin-top:14px">{h}</h3><p>{t}</p></div>'
slide('gist',A,'먼저 결론 세 가지를 숫자로 본다','<div class="row" style="gap:32px">'
 +c('0개','평균을 뚜렷이 이긴 신호','널리 쓰는 신호 38개를 다음 날 시가에 사서 20거래일 들고 간 결과입니다. 26개는 우연과 구별되지 않았고 12개는 평균보다 나빴습니다.')
 +c('57%','변동폭이 이어질 확률','지난 20일 가장 많이 출렁인 5분의 1이 다음 20일에도 그 안에 든 비율입니다. 많이 오른 종목이 또 오를 비율은 23%로, 우연인 20%와 비슷합니다.')
 +c('65%','열흘 안에 되돌아온 돌파','20일 고점을 넘은 종목이 열 거래일 안에 그 가격 아래로 마감한 비율입니다. 돌파 한 번에 흥분할 까닭이 없습니다.')
 +'</div><p class="key" style="margin-top:32px;font-size:32px;padding:24px 34px">그래서 이 강의는 지금 자리를 읽고, 틀렸을 때 나올 곳과 살 양을 정하는 순서를 가르칩니다.</p>',
 SRC+', 2015~2026년 코스피·코스닥 전 종목. 작성자 계산. 방법은 '+str(PG['method'])+'쪽',
 '''결론부터 말씀드리겠습니다. 차트 신호 38개를 전 종목에서 세어 봤더니, 같은 날 아무 종목이나 산 것보다 뚜렷하게 나은 신호는 없었습니다. 그렇다고 차트가 쓸모없다는 뜻은 아닙니다. 차트는 앞으로 얼마나 출렁일지는 꽤 잘 알려 줍니다. 그래서 어디서 틀렸다고 인정할지, 얼마나 살지 정하는 데 쓰면 힘이 됩니다. 오늘 강의의 순서도 그 결론에 맞췄습니다. 여기서 뚜렷하다는 말은 월별 평균으로 계산한 t값이 3을 넘는다는 뜻입니다. 신호를 38개나 시험했으니 기준을 조금 엄하게 잡았습니다.''')
# ── 읽는 순서
S=[('시장','지수는 오르는 중인가, 내리는 중인가','6부'),('주봉','큰 흐름은 어느 국면인가','3부'),('추세','고점과 저점이 어느 쪽으로 가나','3부'),('자리','1년 범위와 앞선 고점, 저점에서 어디쯤인가','3부'),('캔들·거래량','오늘 누가 급했고 몇 명이 모였나','2부'),('변동폭','하루에 보통 얼마나 움직이나','5부'),('계획','어디서 틀렸다고 인정하고 얼마나 살까','6부')]
slide('order',A,'읽는 순서는 큰 것에서 작은 것으로 간다','<div style="display:flex;gap:20px;margin-top:48px">'+''.join(f'<div class="card" style="flex:1;padding:28px 22px;min-height:530px;{"background:#FFE14D" if i==6 else ""}"><p style="font-family:\'Space Grotesk\',\'Gothic A1\',Arial,sans-serif;font-size:72px;line-height:1;font-weight:700;color:{"#16181D" if i==6 else "#FFE14D"}">{i+1}</p><h3 style="font-size:30px;margin-top:24px{";color:#16181D" if i==6 else ""}">{a}</h3><p style="font-size:26px{";color:#16181D" if i==6 else ""}">{b}</p><div style="flex:1"></div><p style="font-size:24px;color:{"#16181D" if i==6 else "#A9AEBA"}">{p}</p></div>' for i,(a,b,p) in enumerate(S))+'</div><p style="margin-top:40px;font-size:32px">작은 것부터 보면 오늘 캔들 하나에 끌려갑니다. 위에서부터 읽으면 이미 답이 정해진 질문이 많습니다.</p>','',
 '''이 일곱 단계가 오늘 배울 내용의 지도입니다. 초보자는 보통 다섯 번째, 그러니까 오늘 캔들부터 봅니다. 순서를 거꾸로 하면 눈앞의 빨간 막대가 전부처럼 느껴집니다. 시장과 주봉을 먼저 보면 오늘 캔들은 그 안의 작은 움직임이라는 것을 알게 됩니다. 마지막 단계인 계획이 이 강의의 목적지입니다. 6부에서 이 순서 그대로 실제 차트 세 장을 읽습니다.''',night=True)
# ── 차트의 부품
d=daily('005930','2026-07-01','2026-12-29'); k=Chart(d,1150,700,vol=.2,right=110); n=len(d)
k.grid([150000,200000,250000,300000]).dates([('2026-07-01','7월'),('2026-08-03','8월'),('2026-09-01','9월'),('2026-10-01','10월'),('2026-11-02','11월'),('2026-12-01','12월')]).candles().line(d['m20'],M20).line(d['m60'],M60).volume()
hi=int(d['h'].argmax()); k.num(hi,d['h'][hi],1,dx=44,dy=6); j=k.i('2026-09-22'); k.num(j,d['m60'][j],2,dy=64); v=int(d['v'].argmax()); k.t.append(f'<p class="num" style="position:absolute;left:{f1(k.x(v)+16)}px;top:{f1(k.base-k.vh-6)}px">3</p>'); k.t.append(f'<p class="num" style="position:absolute;left:{f1(k.x1+48)}px;top:{f1(k.y(275000)-20)}px">4</p>'); k.t.append(f'<p class="num" style="position:absolute;left:{f1(k.x(k.i("2026-10-19"))-20)}px;top:{f1(k.base+2)}px">5</p>')
last=float(d['c'].iloc[-1]); k.hline(last,INK,2,'4 6'); k.lab(k.x1-4,k.y(last)-36,f'{last:,.0f}원','h','e')
slide('parts',B,'차트 한 장은 가격, 시간, 거래량을 그린 것이다','<div class="row">'+k.html('삼성전자 2026년 7월부터 12월 29일까지 일봉 차트. 캔들, 20일선과 60일선, 거래량, 가격 축, 시간 축에 번호를 붙였다')+items([(1,'캔들','하루에 하나씩, 그날의 네 가격을 담습니다.'),(2,'이동평균선','최근 종가의 평균. 주황은 20일, 초록은 60일입니다.'),(3,'거래량','그날 사고판 주식 수입니다.'),(4,'가격 축','같은 간격이 같은 금액인지, 같은 비율인지 봅니다.'),(5,'시간 축','한 칸이 하루인지 한 주인지부터 봅니다.')],gap=22,w='padding-top:4px')+'</div>',
 '삼성전자 일봉, 2026년 7월 1일~12월 29일. '+SRC,
 f'''차트를 처음 보면 복잡해 보이지만 실제로 그려진 정보는 세 가지뿐입니다. 가격, 시간, 거래량입니다. 이동평균선 같은 선은 모두 가격을 다시 계산한 것입니다. 화면을 열면 가장 먼저 한 칸이 하루인지 한 주인지, 가격 눈금이 어떤 방식인지부터 확인하세요. 이 그림은 삼성전자의 2026년 하반기 일봉이고 12월 29일 정규장 종가는 {last:,.0f}원입니다.''')
# ── 캔들 구조
def big(x,o,c,h,l,col,L):   # 큰 캔들 그림
    y=lambda p:40+(100-p)*6.0; a=f'<path d="M{x} {y(h)}V{y(l)}" stroke="{col}" stroke-width="10"/><rect x="{x-75}" y="{y(max(o,c))}" width="150" height="{abs(y(o)-y(c))}" fill="{col}"/>'; t=''
    for p,n,s in L:
        X=x+(95 if s>0 else -95); a+=f'<path d="M{x+(12 if s>0 else -12) if n in("고가","저가") else X-s*15} {y(p)}H{X+s*20}" stroke="{INK}" stroke-width="3"/>'; t+=f'<p class="lab k" style="top:{y(p)-20}px;font-size:32px;{"left:"+str(X+32)+"px" if s>0 else "left:"+str(X-32-90)+"px;width:90px;text-align:right"}">{n}</p>'
    return a,t
a1,t1=big(250,30,78,94,12,UP,[(94,'고가',1),(78,'종가',1),(30,'시가',1),(12,'저가',1)]); a2,t2=big(680,78,30,94,12,DN,[(94,'고가',1),(78,'시가',1),(30,'종가',1),(12,'저가',1)])
fig=f'<div class="fig" style="width:900px;height:690px;flex:none"><svg aria-label="양봉과 음봉의 구조. 양봉은 아래가 시가, 위가 종가이고 음봉은 위가 시가, 아래가 종가다. 위아래 선의 끝이 고가와 저가다" style="position:absolute;left:0;top:0" width="900" height="690" viewBox="0 0 900 690">{a1}{a2}</svg>{t1}{t2}<p class="lab u" style="left:130px;top:628px;width:240px;text-align:center;font-size:36px">양봉</p><p class="lab d" style="left:560px;top:628px;width:240px;text-align:center;font-size:36px">음봉</p></div>'
mini='<div class="fig" style="width:300px;height:230px;flex:none"><svg aria-label="전날 종가보다 낮게 시작해 조금 오른 날은 하루로 보면 내렸지만 빨간 양봉이다" style="position:absolute;left:0;top:0" width="300" height="230" viewBox="0 0 300 230">'+f'<path d="M70 20V130M200 118V212" stroke-width="5" stroke="{UP}"/><rect x="45" y="36" width="50" height="80" fill="{UP}"/><rect x="175" y="138" width="50" height="58" fill="{UP}"/><path d="M95 36H290" stroke="{INK}" stroke-width="3" stroke-dasharray="8 7"/></svg><p class="lab" style="left:112px;top:2px">전날 종가</p></div>'
slide('candle',B,'캔들 하나에 가격 네 개가 들어 있다','<div class="row" style="gap:64px">'+fig+'<div class="stack" style="gap:30px;padding-top:12px"><div><h3>몸통은 시가와 종가 사이</h3><p style="font-size:26px;margin-top:6px">종가가 시가보다 높으면 빨간 양봉, 낮으면 파란 음봉입니다. 미국 사이트는 초록이 상승, 빨강이 하락이니 색부터 확인합니다.</p></div><div><h3>꼬리는 갔다가 돌아온 가격</h3><p style="font-size:26px;margin-top:6px">위로 뻗은 선의 끝이 고가, 아래로 뻗은 선의 끝이 저가입니다.</p></div><div class="card" style="flex-direction:row;gap:28px;align-items:center;padding:24px 28px">'+mini+'<div><h3>색은 전날과 상관없다</h3><p style="font-size:26px;margin-top:6px">전날보다 내린 날도 시가보다 높게 끝나면 빨간 봉입니다.</p></div></div></div></div>',
 '색 기준: 전국투자자교육협의회 투자 가이드(2021.7)',
 '''캔들 하나에는 네 가지 가격이 들어 있습니다. 하루를 시작한 시가, 가장 높았던 고가, 가장 낮았던 저가, 마지막 종가입니다. 우리나라는 종가가 시가보다 높으면 빨간색, 낮으면 파란색으로 칠합니다. 해외 사이트는 반대로 초록이 상승이고 빨강이 하락인 곳이 많아서 처음 보면 헷갈립니다. 하나 더 중요한 점은 색이 전날과의 비교가 아니라는 것입니다. 전날보다 5% 내린 채 시작해서 2% 만회하고 끝난 날은 손실이 났는데도 빨간 봉입니다. 참고로 2015년부터 지금까지 전 종목의 하루를 모두 세어 보면 양봉이 44%, 음봉이 53%로 음봉이 더 많습니다.''')
# ── 시간 단위
a,b='2026-01-02','2026-12-29'; w0=daily('005380',a,b); w1=weekly('005380',a,b); w2=weekly('005380','2026-01-01','2026-12-31',rule='ME'); H=[]
lo,hi=w0['l'].min()*.97,w0['h'].max()*1.03
for x,t,sb in ((w0,'일봉',f'{len(w0)}개'),(w1,'주봉',f'{len(w1)}개'),(w2,'월봉',f'{len(w2)}개')):
    k=Chart(x,536,560,vol=0,right=84,lo=lo,hi=hi); k.grid([300000,500000,700000]); k.dates([(int(len(x)*q),m) for q,m in ((.0,'1월'),(.25,'4월'),(.5,'7월'),(.75,'10월'))] if len(x)>20 else [(0,'1월'),(3,'4월'),(6,'7월'),(9,'10월')]); k.candles(); H.append(f'<div><div style="display:flex;gap:14px;align-items:baseline"><h3>{t}</h3><p style="font-size:26px">캔들 {sb}</p></div>'+k.html(f'현대차 2026년 {t} 차트')+'</div>')
slide('frames',B,'봉을 묶으면 잔물결이 사라지고 흐름이 남는다','<div class="row" style="gap:44px;margin-top:28px">'+''.join(H)+'</div><p style="margin-top:22px">다섯 날의 일봉을 묶으면 주봉 하나가 됩니다. 첫날 시가, 다섯 날의 최고와 최저, 마지막 날 종가를 씁니다. 정보가 느는 것이 아니라 보는 거리가 멀어집니다.</p>',
 '현대차 2026년 1월 2일~12월 29일. '+SRC,
 '''세 그림은 모두 같은 회사의 같은 1년입니다. 왼쪽 일봉에서는 하루하루 출렁임이 크게 느껴지고, 오른쪽 월봉에서는 올랐다가 내려온 큰 흐름만 보입니다. 주봉 하나는 그 주 첫날의 시가, 한 주의 최고가와 최저가, 마지막 날의 종가로 만듭니다. 새로운 정보가 생기는 것이 아니라 같은 정보를 멀리서 보는 것입니다. 며칠 들고 갈 생각이면 일봉과 주봉을, 몇 달 들고 갈 생각이면 주봉과 월봉을 봅니다.''')
# ── 로그 눈금
x=weekly('086520','2020-01-01','2026-12-29'); L=[]; lo1=x['l'][:26].min(); i1=int(x['l'][:26].argmin()); seg=x[(x.d>='2021-06-01')&(x.d<='2022-01-31')]; h1=seg['h'].max(); i2=int(seg['h'].idxmax()); h2=x['h'].max(); i3=int(x['h'].argmax())
for lg,t in ((False,'보통 눈금: 같은 간격이 같은 금액'),(True,'로그 눈금: 같은 간격이 같은 비율')):
    k=Chart(x,824,600,vol=0,right=110,log=lg,lo=(x['l'].min()*.85 if lg else 0),hi=h2*(1.25 if lg else 1.04)); k.grid([3000,10000,30000,100000,300000] if lg else [100000,200000,300000]).dates([('2020-01-03','2020'),('2021-01-08','2021'),('2022-01-07','2022'),('2023-01-06','2023'),('2024-01-05','2024'),('2025-01-03','2025'),('2026-01-02','2026')]).candles()
    k.seg([(i1,lo1),(i2,h1)],INK,5,arrow=True); k.at((i1+i2)//2,(lo1*h1)**.5 if lg else h1,f'{h1/lo1:.0f}배',cls='h',dx=(-54 if lg else -10),dy=(-52 if lg else -64)); L.append(f'<div><h3>{t}</h3>'+k.html('에코프로 2020~2026년 주봉, '+t,'margin-top:10px')+'</div>')
slide('logscale',B,'눈금을 바꾸면 같은 주가가 다르게 보인다','<div class="row" style="gap:48px;margin-top:28px">'+''.join(L)+'</div>',
 f'에코프로 주봉(수정주가), 2020년 1월~2026년 12월 29일. '+SRC,
 f'''두 그림은 같은 주가입니다. 왼쪽은 한 칸이 같은 금액이고 오른쪽은 한 칸이 같은 비율입니다. 에코프로는 2020년 3월 저점에서 2021년 말 고점까지 {h1/lo1:.0f}배 올랐습니다. 왼쪽 그림에서는 이 구간이 바닥에 붙은 평평한 선처럼 보입니다. 오른쪽에서는 가파른 상승으로 보입니다. 주식 수익은 금액이 아니라 비율로 생기므로 몇 년 치를 볼 때는 로그 눈금이 맞습니다. 몇 달짜리 짧은 차트에서는 차이가 크지 않습니다. 보통 차트 설정에서 로그라고 적힌 칸을 켜면 됩니다.''')
# ── 수정주가
r=daily('247540','2022-04-01','2022-09-30',raw=True); z=daily('247540','2022-04-01','2022-09-30'); L=[]
q=r[r.d=='2022-06-27'].index[0]; p0,p1=r['c'][q-1],r['c'][q]; real=z['c'][q]/z['c'][q-1]-1
for y,t,s_ in ((r,'수정하지 않은 주가',0),(z,'수정주가',1)):
    k=Chart(y,824,590,vol=0,right=110,lo=0,hi=(560000 if not s_ else 160000)); k.grid([100000,300000,500000] if not s_ else [50000,100000,150000]).dates([('2022-04-01','4월'),('2022-05-02','5월'),('2022-06-02','6월'),('2022-07-01','7월'),('2022-08-01','8월'),('2022-09-01','9월')]).candles()
    if not s_: k.at(q,(p0+p1)/2,f'하루에 −{100-p1/p0*100:.0f}%','h',dx=26,dy=-20,an='s')
    else: k.ring(q,z['c'][q],26); k.at(q,z['c'][q],f'그날 실제 등락 +{real*100:.0f}%','h',dx=0,dy=-86)
    L.append(f'<div><h3>{t}</h3>'+k.html(f'에코프로비엠 2022년 4~9월 일봉, {t}','margin-top:10px')+'</div>')
slide('adjust',B,'수정주가가 아니면 없던 폭락이 그려진다','<div class="row" style="gap:48px;margin-top:28px">'+''.join(L)+'</div>',
 '에코프로비엠, 2022년 6월 27일 무상증자 권리락(1주당 3주). '+SRC+'. 개념은 이코노미스트(2023.3)',
 f'''에코프로비엠은 2022년에 한 주를 가진 사람에게 세 주를 공짜로 더 주는 무상증자를 했습니다. 주식 수가 네 배가 되니 한 주 값은 4분의 1로 낮춰 다시 시작합니다. 왼쪽처럼 고치지 않은 차트에서는 하루에 {abs(p1/p0*100-100):.0f}% 떨어진 것처럼 보입니다. 하지만 그날 주가는 기준 가격보다 {real*100:.0f}% 올랐습니다. 액면분할, 무상증자, 유상증자가 있었던 종목은 모두 이런 일이 생깁니다. 차트 설정에서 수정주가가 켜져 있는지 꼭 확인하세요. 1년 최고가나 이동평균선도 수정주가로 계산해야 맞습니다. 이 강의의 모든 차트와 계산은 수정주가입니다. 현금배당은 반영하지 않았습니다.''')
# ── 종가가 여러 개
def bar(y,L):
    s='';t=''
    for a,b,c,n,q in L:
        x0,x1=(a-8)*126,(b-8)*126; s+=f'<rect x="{x0:.1f}" y="{y}" width="{x1-x0:.1f}" height="84" fill="{c}"/>'
        if n: t+=f'<p class="lab" style="left:{x0:.1f}px;top:{y+27}px;width:{x1-x0:.1f}px;text-align:center;color:{q};font-weight:700">{n}</p>'
    return s,t
s1,t1=bar(76,[(9,15.5,'#16181D','정규장','#FAFAF6'),(15.5,15.53,'#FFE14D','',''),(15+2/3,16,'#B9B7AC','',''),(16,20,'#6B7080','애프터마켓','#FAFAF6')]); s2,t2=bar(216,[(8,8+5/6,'#B9B7AC','프리','#16181D'),(9.01,15+1/3,'#6B7080','메인마켓','#FAFAF6'),(15+2/3,20,'#6B7080','애프터마켓','#FAFAF6')])
tk=''.join(f'<p class="lab" style="left:{(h-8)*126-30}px;top:320px;width:60px;text-align:center">{h}시</p>' for h in (8,9,12,15,16,20)); X=(15.5-8)*126
tl=f'<div class="fig" style="width:1516px;height:356px;flex:none"><svg aria-label="평일 거래 시간. 한국거래소는 9시부터 15시 30분 정규장, 16시부터 20시 애프터마켓. 넥스트레이드는 8시부터 20시까지. 정규장 종가는 15시 30분에 정해진다" style="position:absolute;left:0;top:0" width="1516" height="356" viewBox="0 0 1516 356">{s1}{s2}<path d="M{X} 44V306" stroke="{UP}" stroke-width="5"/></svg>{t1}{t2}{tk}<p class="lab u" style="left:{X-300}px;top:2px;width:600px;text-align:center;font-size:28px">정규장 종가 오후 3시 30분</p></div>'
slide('closes',B,'종가가 하나가 아니라서 기준을 정하고 본다',f'<div style="display:flex;gap:20px;margin-top:24px;align-items:flex-start"><div class="stack" style="width:160px;padding-top:100px;gap:74px"><h3 style="font-size:28px">한국거래소</h3><h3 style="font-size:28px">넥스트<br>레이드</h3></div>{tl}</div><div class="row" style="gap:32px;margin-top:20px"><div class="card" style="flex:1"><h3>일봉의 종가는 오후 3시 30분</h3><p style="font-size:26px">다음 날 등락률의 기준도 이 가격입니다. 9월 14일부터 저녁 거래가 생겨 화면의 현재가는 밤 8시까지 바뀝니다.</p></div><div class="card" style="flex:1"><h3>같은 날 다른 숫자</h3><p style="font-size:26px">12월 30일 한미약품의 정규장 종가는 451,500원, 저녁 7시 1분 가격은 450,500원이었습니다.</p></div><div class="card" style="flex:1"><h3>설정에서 확인할 것</h3><p style="font-size:26px">차트가 한국거래소만인지, 넥스트레이드까지 합친 것인지에 따라 고가, 저가, 거래량이 달라집니다.</p></div></div>',
 '스마트투데이(2026.9.14), 뉴스투데이(2026.9.10), 쿠키뉴스(2026.12.23), 다음 금융 시세(2026.12.30 19:01)',
 '''2026년 9월 14일부터 한국거래소도 오후 4시부터 8시까지 애프터마켓을 엽니다. 넥스트레이드는 아침 8시부터 밤 8시까지 거래합니다. 그래서 저녁에 앱을 열면 보이는 현재가가 그날의 종가가 아닐 수 있습니다. 애프터마켓이 문을 연 첫날에도 정규장 종가를 어디서 보느냐는 혼란이 있었습니다. 일봉을 읽을 때는 오후 3시 30분에 정해진 정규장 종가로 통일하세요. 다음 날의 상한가, 하한가와 등락률도 이 가격을 기준으로 계산합니다. 넥스트레이드 시간 가운데 프리마켓은 8시부터 8시 50분, 메인마켓은 9시 직후부터 3시 20분까지입니다. 이 강의의 통계는 모두 한국거래소 시세입니다.''')
