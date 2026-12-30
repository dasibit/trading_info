from lib import *
import json
P5=PARTS[5]; sig=pd.read_csv(R+'out/signals.csv').set_index('신호'); M=json.load(open(R+'out/more.json')); RB=json.load(open(R+'out/robust.json'))
sg=lambda v,n=1:('+' if round(v,n)>0 else '−' if round(v,n)<0 else '')+f'{abs(v):.{n}f}'
# ── 보조지표끼리 닮은 정도
co=np.array(M['지표상관']); nm=['RSI','스토캐스틱','CCI','볼린저 %B','20일 이격도','10일 상승률','MACD']; n=6; cs=104; X0,Y0=200,20; a='';t=''
def shade(v):   # 옅은 회색에서 검정으로
    q=(v-.75)/.25; q=min(max(q,0),1); c0,c1=np.array([239,238,231]),np.array([22,24,29]); r=(c0+(c1-c0)*q**.9).astype(int); return '#%02X%02X%02X'%tuple(r),q
for i in range(n):
    for j in range(n):
        if j>i: continue
        v=co[i,j]; c,q=shade(v if i!=j else .75); x,y=X0+j*cs,Y0+i*cs
        if i==j: a+=f'<rect x="{x}" y="{y}" width="{cs-4}" height="{cs-4}" fill="#FFE14D"/>'; t+=f'<p class="lab k" style="left:{x-4}px;top:{y+(34 if i!=1 else 18)}px;width:{cs+4}px;text-align:center;font-size:25px;line-height:1.3">{["RSI","스토<br>캐스틱","CCI","%B","이격도","상승률"][i]}</p>'; continue
        a+=f'<rect x="{x}" y="{y}" width="{cs-4}" height="{cs-4}" fill="{c}"/>'; t+=f'<p class="lab" style="left:{x}px;top:{y+34}px;width:{cs-4}px;text-align:center;font-size:28px;font-weight:700;color:{"#FAFAF6" if q>.35 else "#16181D"}">{v:.2f}</p>'
    t+=f'<p class="lab k" style="left:0;top:{Y0+i*cs+36}px;width:{X0-16}px;text-align:right">{nm[i]}</p>'
fig=f'<div class="fig" style="width:850px;height:690px;flex:none"><svg aria-label="보조지표 여섯 가지의 순위 상관계수 표. 모두 0.79에서 0.94 사이로 서로 매우 닮았다" style="position:absolute;left:0;top:0" width="850" height="690" viewBox="0 0 850 690">{a}</svg>{t}</div>'
rows=''.join(f'<tr><td><b>{a_}</b></td><td>{b_}</td><td>{c_}</td></tr>' for a_,b_,c_ in (('추세','이동평균선, MACD','어느 쪽으로 가나'),('쏠림','RSI, 스토캐스틱, CCI','최근에 얼마나 일방적이었나'),('변동폭','볼린저밴드, ATR','하루에 얼마나 움직이나'),('거래량','거래량, OBV, VWAP','몇 명이 끼었나')))
slide('indic',P5,'보조지표는 가격을 다시 계산한 것이다','<div class="row" style="gap:52px;margin-top:26px">'+fig+f'<div class="stack" style="gap:26px;flex:1"><table style="font-size:26px"><tr><th style="width:17%">갈래</th><th style="width:44%">지표</th><th>묻는 것</th></tr>{rows}</table><div><h3>여섯이 찬성해도 한 표</h3><p style="font-size:26px;margin-top:6px">왼쪽 숫자가 1에 가까울수록 같은 말을 합니다. 널리 쓰는 여섯 지표의 닮은 정도는 0.79~0.94였습니다. 모두 최근 며칠의 가격만 넣고 계산하기 때문입니다.</p></div><div class="key" style="font-size:28px">갈래마다 하나씩, 많아야 두세 개만 켭니다.</div></div></div>',
 '순위 상관계수, 5거래일마다 전 종목. '+SRC+', 작성자 계산. 지표를 한두 개만 쓰라는 권고: 전국투자자교육협의회(2021)',
 '''보조지표는 이름이 많아서 어렵게 느껴집니다. 하지만 대부분은 가격을 다른 방식으로 다시 계산한 것입니다. 왼쪽 표는 널리 쓰는 여섯 지표가 서로 얼마나 닮았는지를 숫자로 잰 것입니다. 1이면 완전히 같은 말이고 0이면 아무 관계가 없습니다. 가장 낮은 것이 0.79, 가장 높은 것이 0.94입니다. 그러니 RSI와 스토캐스틱과 CCI가 동시에 과매도라고 해서 근거가 세 개 생기는 것이 아닙니다. 같은 사람에게 세 번 물어본 것입니다. 지표는 묻는 것이 다른 갈래에서 하나씩만 고르세요. 추세 하나, 쏠림 하나, 변동폭 하나, 거래량 하나면 충분합니다. 전국투자자교육협의회도 지표를 모두 알 필요는 없고 한두 개를 골라 보조로 쓰라고 권합니다.''')
# ── RSI
full=daily('086520','2022-06-01','2023-12-31'); c=full['c'].to_numpy(); u=np.zeros(len(c)); rs=np.full(len(c),np.nan); up=dn=0
for i in range(1,len(c)):
    x=c[i]-c[i-1]; p,q=max(x,0),max(-x,0)
    if i<=14: up+=p/14; dn+=q/14
    else: up=(up*13+p)/14; dn=(dn*13+q)/14
    if i>=14: rs[i]=100*up/(up+dn)
full['rsi']=rs; d=cut(full,'2022-12-01','2023-08-31'); k=Chart(d,1130,690,vol=.27,right=104,lo=0,hi=310000); k.grid([100000,200000,300000]).dates([('2022-12-01','12월'),('2023-02-01','2월'),('2023-04-03','4월'),('2023-06-01','6월'),('2023-08-01','8월')]).candles()
yr=lambda v:k.base-(v/100)*k.vh; k.a.append(f'<rect x="{k.x0}" y="{yr(100):.0f}" width="{k.x1-k.x0:.0f}" height="{yr(70)-yr(100):.0f}" fill="{MARK}" opacity=".6"/>'); 
for v in (70,30): k.a.append(f'<path d="M{k.x0} {yr(v):.1f}H{k.x1:.0f}" stroke="#8F8D83" stroke-width="2" stroke-dasharray="6 6"/>'); k.lab(k.x1+10,yr(v)-14,str(v))
k.a.append('<path d="M'+'L'.join(f'{k.x(i):.1f} {yr(v):.1f}' for i,v in enumerate(d['rsi']))+f'" fill="none" stroke="{M200}" stroke-width="4" stroke-linejoin="round"/>'); f0=int(np.argmax(d['rsi'].to_numpy()>70)); pk=int(d['h'].argmax()); ov=int((d['rsi'][f0:pk+1]>70).sum()); k.dot(f0,d['c'][f0],10); k.at(f0,d['c'][f0],f'{d["d"][f0].month}월 {d["d"][f0].day}일, 처음 70을 넘음','k',dx=-2,dy=-92,an='m') if f0>20 else k.lab(k.x0+6,k.y(d['c'][f0])-96,f'{d["d"][f0].month}월 {d["d"][f0].day}일, 처음 70을 넘음','k'); k.lab(k.x0+4,yr(100)-36,'RSI(14일)','c')
g=d['h'][pk]/d['c'][f0]; k.at(pk,d['h'][pk],f'그 뒤 {g:.0f}배','u',dx=-24,dy=4,an='e'); lo_,hi_=sig.loc['RSI 30 아래'],sig.loc['RSI 70 위']
slide('rsi',P5,'RSI는 최근 상승이 얼마나 쏠렸는지 잰다','<div class="row" style="gap:56px;margin-top:30px">'+k.html('에코프로 2022년 12월~2023년 8월 일봉과 RSI. RSI가 70을 처음 넘은 뒤에도 주가는 여러 배 올랐다')+f'<div class="stack" style="gap:26px;flex:1"><div><h3>계산</h3><p style="font-size:26px;margin-top:6px">14일 동안 오른 폭이 오르내린 폭 전체에서 차지하는 비율. 70을 넘으면 과매수, 30 아래면 과매도라고 부릅니다.</p></div><div><h3>과매수는 팔 때가 아니다</h3><p style="font-size:26px;margin-top:6px">에코프로는 70을 넘은 날이 고점까지 {ov}일이었고, 그사이 주가는 {g:.0f}배가 됐습니다.</p></div><div class="card" style="gap:10px;padding:26px 28px"><h3>신호 뒤 20일, 평균과의 차이</h3><p style="font-size:27px">30 아래로 내려감 <b style="color:#CC2036">{sg(lo_["20일차이"])}%p</b><br>오른 비율 {lo_["오른비율"]:.0f}%(같은 날 {lo_["같은날"]:.0f}%)</p><p style="font-size:27px">70 위로 올라감 <b style="color:#1D58C6">{sg(hi_["20일차이"])}%p</b><br>오른 비율 {hi_["오른비율"]:.0f}%(같은 날 {hi_["같은날"]:.0f}%)</p></div></div></div>',
 '에코프로 일봉(수정주가). '+SRC+'. '+CALC,
 f'''RSI는 최근 14일 동안 오른 날의 힘이 전체에서 얼마나 되는지를 0에서 100 사이로 나타낸 숫자입니다. 70을 넘으면 너무 많이 샀다, 30 아래면 너무 많이 팔았다고 읽습니다. 그런데 정말 강한 종목은 70을 넘긴 채로 몇 달을 갑니다. 에코프로는 2023년 초 처음 70을 넘은 뒤 여름 고점까지 {g:.0f}배가 됐습니다. 70에 팔았다면 거의 다 놓친 셈입니다. 전 종목으로 세어 보면 30 아래로 내려간 종목은 다음 20일 동안 평균보다 {lo_["20일차이"]:.1f}%포인트 나았고 오른 비율도 54%로 높았습니다. 이 강의에서 시험한 신호 38개 가운데 가장 나은 값이지만, t값이 {lo_["t20"]:.1f}이라 우연이 아니라고 말하기에는 모자랍니다. 70 위로 올라간 쪽은 평균보다 {abs(hi_["20일차이"]):.1f}%포인트 못했습니다. 그러니 RSI는 사고파는 신호가 아니라, 지금 얼마나 쏠려 있는지 보는 눈금으로 씁니다.''')
# ── MACD와 볼린저밴드
x=daily('034020','2024-06-01','2025-08-29'); c=x['c']; e=lambda s,n:s.ewm(span=n,adjust=False).mean(); x['mc']=e(c,12)-e(c,26); x['sg']=e(x['mc'],9); sd=c.rolling(20).std(ddof=0); x['up']=x['m20']+2*sd; x['dn']=x['m20']-2*sd; d=cut(x,'2024-10-02','2025-07-31'); ds=[('2024-10-02','10월'),('2025-01-02','1월'),('2025-04-01','4월'),('2025-07-01','7월')]
k=Chart(d,824,560,vol=.3,right=104); k.grid([20000,40000,60000]).dates(ds).candles(); m=max(d['mc'].abs().max(),d['sg'].abs().max()); mid=k.base-k.vh/2; ym=lambda v:mid-v/m*k.vh/2*.95; hs=d['mc']-d['sg']; bw=k.bw*.7
k.a.append(f'<path d="{"".join(f"M{k.x(i)-bw/2:.1f} {mid:.1f}h{bw:.1f}V{ym(v):.1f}h-{bw:.1f}z" for i,v in enumerate(hs) if v>=0)}" fill="{UP}" opacity=".45"/><path d="{"".join(f"M{k.x(i)-bw/2:.1f} {mid:.1f}h{bw:.1f}V{ym(v):.1f}h-{bw:.1f}z" for i,v in enumerate(hs) if v<0)}" fill="{DN}" opacity=".45"/>'); 
for q,cl in (('mc',INK),('sg',M20)): k.a.append('<path d="M'+'L'.join(f'{k.x(i):.1f} {ym(v):.1f}' for i,v in enumerate(d[q]))+f'" fill="none" stroke="{cl}" stroke-width="4"/>')
k.lab(k.x0+4,k.base-k.vh-14,'검은 선 MACD, 주황 선 신호선','k'); k1=k
k=Chart(d,824,560,vol=0,right=104); k.grid([20000,40000,60000]).dates(ds); pts=[(k.x(i),k.y(v)) for i,v in enumerate(d['up'])]+[(k.x(i),k.y(v)) for i,v in reversed(list(enumerate(d['dn'])))]; k.a.append('<path d="M'+'L'.join(f'{a_:.1f} {b_:.1f}' for a_,b_ in pts)+'z" fill="#E3DCF5"/>'); k.candles().line(d['m20'],M200,4); wd=(d['up']-d['dn'])/d['m20']; 
j=int(wd.argmin()); k.at(j,d['up'][j],'폭이 좁아짐','c',dy=-56); q=int(wd.argmax()); k.at(q,d['dn'][q],'폭이 벌어짐','c',dy=26,dx=0); k2=k; mu,md,bu,bd=[sig['20일차이'][z] for z in ('MACD 상향 교차','MACD 하향 교차','볼린저 위 돌파','볼린저 아래 이탈')]
slide('macdbb',P5,'MACD는 속도를, 볼린저밴드는 폭을 보여 준다','<div class="row" style="gap:48px;margin-top:26px">'+f'<div><h3>MACD: 짧은 평균과 긴 평균의 거리</h3>{k1.html("두산에너빌리티 일봉과 MACD","margin-top:8px")}<p style="font-size:26px;margin-top:10px">0보다 위면 최근이 더 비쌉니다. 신호선을 넘은 뒤 20일의 차이는 위로 {sg(mu)}, 아래로 {sg(md)}%포인트로 없는 것과 같았습니다.</p></div><div><h3>볼린저밴드: 평소 움직이는 폭</h3>{k2.html("두산에너빌리티 일봉과 볼린저밴드","margin-top:8px")}<p style="font-size:26px;margin-top:10px">20일 평균에서 표준편차 두 배까지. 위로 뚫은 뒤 20일은 {sg(bu)}, 아래로 뚫은 뒤는 {sg(bd)}%포인트였습니다.</p></div></div>',
 '두산에너빌리티, 2024년 10월~2025년 7월. 설정 12·26·9일, 20일·2배. '+SRC+', 작성자 계산',
 f'''MACD는 12일 평균에서 26일 평균을 뺀 값입니다. 0보다 크면 최근 가격이 더 비싸다, 그러니까 오르는 속도가 붙어 있다는 뜻입니다. 이 값을 다시 9일로 평균 낸 것이 신호선이고, 둘이 엇갈리는 날을 사고파는 때로 가르칩니다. 전 종목으로 보면 위로 엇갈린 날이 28만 번 넘게 있었는데 그 뒤 성적은 평균과 똑같았습니다. 너무 자주 나오고 너무 늦기 때문입니다. 볼린저밴드는 20일 평균 위아래로 평소에 움직이는 폭을 띠로 그린 것입니다. 띠가 좁아지면 요즘 조용하다는 뜻이고, 벌어지면 크게 출렁인다는 뜻입니다. 띠를 위로 뚫은 종목은 평균보다 {abs(bu):.1f}%포인트 못했습니다. 두 지표 모두 방향을 맞히는 데는 도움이 되지 않지만, 볼린저밴드의 폭은 다음 장에서 볼 변동폭과 바로 이어집니다.'''.replace('28만 번 넘게',f'{sig["횟수"]["MACD 상향 교차"]/1e4:.0f}만 번'))
# ── 변동폭의 지속
v,q=M['변동폭'],M['방향']; bars=[('가장 많이 출렁인 5분의 1',v['top'],1),('가장 조용한 5분의 1',v['bot'],1),('가장 많이 오른 5분의 1',q['top'],0),('가장 많이 내린 5분의 1',q['bot'],0)]; W=820; sc=8.2; a='';t=''
for i,(n_,p,h) in enumerate(bars):
    y=30+i*104+(30 if i>1 else 0); a+=f'<rect x="0" y="{y+38}" width="{p*sc:.0f}" height="46" fill="{INK if h else "#B9B7AC"}"/>'; t+=f'<p class="lab{" k" if h else ""}" style="left:0;top:{y}px;font-size:27px">{n_}</p><p class="lab k" style="left:{p*sc+14:.0f}px;top:{y+40}px;font-size:34px">{p:.0f}%</p>'
x20=20*sc; a+=f'<path d="'+''.join(f'M{x20} {30+i*104+(30 if i>1 else 0)+38}v46' for i in range(4))+f'M{x20} 476v24" stroke="{UP}" stroke-width="5"/>'; t+=f'<p class="lab u" style="left:{x20+12}px;top:472px">우연이면 20%</p>'
f1_=f'<div class="fig" style="width:{W}px;height:520px"><svg aria-label="지난 20일 순위가 다음 20일에도 이어질 확률. 변동폭은 57%와 65%, 수익률은 23%와 20%" style="position:absolute;left:0;top:0" width="{W}" height="520" viewBox="0 0 {W} 520">{a}</svg>{t}</div>'
z=RB['20%하락 변동폭']; a='';t='' 
for i,p in enumerate(z):
    x=10+i*150; hgt=p*6.4; a+=f'<rect x="{x}" y="{430-hgt:.0f}" width="122" height="{hgt:.0f}" fill="{INK if i in(0,4) else "#B9B7AC"}"/>'; t+=f'<p class="lab k" style="left:{x}px;top:{430-hgt-46:.0f}px;width:122px;text-align:center;font-size:32px">{p:.0f}%</p>'
t+='<p class="lab" style="left:0;top:444px;width:142px;text-align:center">가장 조용</p><p class="lab" style="left:600px;top:444px;width:142px;text-align:center">가장 출렁</p>'
f2_=f'<div class="fig" style="width:760px;height:480px"><svg aria-label="지난 20일 변동폭으로 다섯 무리로 나눈 뒤 60일 안에 20% 넘게 빠진 비율. 조용한 무리 17%, 출렁인 무리 56%" style="position:absolute;left:0;top:0" width="760" height="480" viewBox="0 0 760 480">{a}</svg>{t}</div>'
slide('vol',P5,'변동폭은 방향보다 훨씬 잘 이어진다','<div class="row" style="gap:72px;margin-top:28px">'+f'<div><h3>다음 20일에도 같은 무리에 남은 비율</h3><div style="margin-top:12px">{f1_}</div></div><div><h3>60일 안에 20% 넘게 빠진 적이 있는 비율</h3><div style="margin-top:12px">{f2_}</div></div></div><p class="key" style="margin-top:18px">차트가 가장 잘 알려 주는 것은 앞으로 얼마나 출렁일지입니다. 그래서 변동폭부터 재고 살 양을 정합니다.</p>',
 '변동폭=하루 고가와 저가의 차이를 20일 평균한 것. '+SRC+'. '+CALC,
 f'''이 장이 오늘 강의에서 가장 중요한 결과입니다. 전 종목을 지난 20일 동안 출렁인 폭으로 줄 세워 다섯 무리로 나눕니다. 가장 많이 출렁인 무리가 다음 20일에도 그 무리에 남은 비율이 {v["top"]:.0f}%입니다. 가장 조용한 무리는 {v["bot"]:.0f}%가 그대로 조용했습니다. 아무 관계가 없다면 20%여야 합니다. 이번에는 수익률로 똑같이 해 봅니다. 가장 많이 오른 무리가 또 가장 많이 오른 비율은 {q["top"]:.0f}%, 가장 많이 내린 무리는 {q["bot"]:.0f}%입니다. 거의 우연과 같습니다. 그러니 차트를 보고 내일 오를지 묻기보다 앞으로 얼마나 흔들릴지 물어야 합니다. 오른쪽 그림이 그 쓸모를 보여 줍니다. 가장 조용한 무리는 두 달 안에 20% 넘게 빠진 적이 있는 비율이 {z[0]:.0f}%인데, 가장 출렁인 무리는 {z[4]:.0f}%입니다. 같은 돈을 넣으면 위험이 세 배쯤 다르다는 뜻입니다.''')
# ── ATR
s_=M['손절']; W=760; a='';t=''
for i,(n_,k_) in enumerate((('0.5배','0.5'),('1배','1'),('1.5배','1.5'),('2배','2'),('3배','3'))):
    y=16+i*92; p=s_[k_]; a+=f'<rect x="120" y="{y}" width="{p*6.6:.0f}" height="58" fill="{INK if k_=="2" else "#B9B7AC"}"/>'; t+=f'<p class="lab{" k" if k_=="2" else ""}" style="left:0;top:{y+12}px;width:104px;text-align:right;font-size:28px">{n_}</p><p class="lab k" style="left:{120+p*6.6+14:.0f}px;top:{y+10}px;font-size:32px">{p:.0f}%</p>'
f3=f'<div class="fig" style="width:{W}px;height:470px"><svg aria-label="손절 폭을 ATR의 몇 배로 잡느냐에 따라 10일 안에 손절선에 닿은 비율. 1배 59%, 2배 28%, 3배 12%" style="position:absolute;left:0;top:0" width="{W}" height="470" viewBox="0 0 {W} 470">{a}</svg>{t}</div>'
at=M['ATR중앙']; pr=50000; atr=round(pr*at/100/10)*10; stop=2*atr; cash=10_000_000; risk=cash*.01; q_=int(risk//stop); tb=''.join(f'<tr><td>{a_}</td><td style="text-align:right">{b_}</td></tr>' for a_,b_ in (('계좌',f'{cash/1e4:,.0f}만원'),('한 번에 잃어도 되는 돈(1%)',f'{risk/1e4:,.0f}만원'),('주가',f'{pr:,}원'),(f'ATR(하루 평균 변동폭, {at:.1f}%)',f'{atr:,}원'),('손절 폭(ATR의 2배)',f'{stop:,}원'),('살 양 = 10만원 ÷ 손절 폭',f'<b>{q_}주</b>'),('들어가는 돈',f'{q_*pr/1e4:,.0f}만원')))
slide('atr',P5,'ATR로 손절 폭과 살 양을 정한다','<div class="row" style="gap:72px;margin-top:28px">'+f'<div><h3>열흘 안에 손절선에 닿은 비율</h3><p style="font-size:26px;margin-top:4px">손절 폭을 ATR의 몇 배로 잡았는지에 따라</p><div style="margin-top:16px">{f3}</div></div><div style="flex:1"><h3>계산 예</h3><table style="font-size:28px;margin-top:12px">{tb}</table><p style="font-size:26px;margin-top:22px">손절 폭이 하루 변동폭보다 좁으면 방향이 맞아도 걸려 나옵니다. 넓게 잡고, 그만큼 적게 삽니다.</p></div></div>',
 f'아무 날에나 샀다고 치고 20만 번 뽑아 셈. 전 종목 ATR의 가운데값은 주가의 {at:.1f}%. '+SRC+', 작성자 계산',
 f'''ATR은 하루에 평균 얼마나 움직이는지를 잰 숫자입니다. 전날 종가까지 넣어 하루의 최고와 최저 차이를 구하고 14일 동안 평균을 냅니다. 우리나라 종목의 가운데값은 주가의 {at:.1f}%입니다. 손절 폭을 이 값과 견줘서 정합니다. 아무 날이나 사서 ATR 한 배 아래에 손절을 걸면 열흘 안에 {s_["1"]:.0f}%가 걸립니다. 두 배면 {s_["2"]:.0f}%, 세 배면 {s_["3"]:.0f}%입니다. 흔히 말하는 3% 손절은 열흘 안에 {M["손절고정"]["3"]:.0f}%가 걸립니다. 오른쪽은 계산 예입니다. 천만 원 계좌에서 한 번에 1%, 십만 원까지만 잃기로 하고, 주가 5만 원짜리의 손절 폭을 ATR 두 배인 {stop:,}원으로 잡으면 {q_}주를 살 수 있습니다. 들어가는 돈은 {q_*pr/1e4:.0f}만 원입니다. 출렁임이 두 배인 종목이라면 절반만 사야 합니다. 이렇게 하면 어떤 종목을 사도 한 번에 잃는 돈이 비슷해집니다. 수수료와 세금, 갭으로 손절 가격보다 더 나쁘게 팔릴 위험은 뺀 계산입니다.''')
