from lib import *
import json
P2=PARTS[2]; sig=pd.read_csv(R+'out/signals.csv').set_index('신호'); M=json.load(open(R+'out/more.json'))
sg=lambda v,n=1:('+' if v>0 else '−' if round(v,n)<0 else '')+f'{abs(v):.{n}f}'
# ── 캔들 모양 열한 가지
def mini(L,w=150,h=150):
    a='';n=len(L);g=w/(n+.6);bw=min(30,g*.62)
    for i,(o,c,hh,l) in enumerate(L):
        x=g*(i+.8); y=lambda p:h-6-p*(h-12)/100; col=UP if c>=o else DN; t,b=y(max(o,c)),y(min(o,c)); a+=f'<path d="M{x:.1f} {y(hh):.1f}V{y(l):.1f}" stroke="{col}" stroke-width="4"/><rect x="{x-bw/2:.1f}" y="{t:.1f}" width="{bw:.1f}" height="{max(b-t,4):.1f}" fill="{col}"/>'
    return f'<svg data-alt="decorative" style="position:absolute;left:0;top:0" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{a}</svg>'
C=[('장대양봉','사는 쪽이 하루 내내 이겼다',[(12,88,94,8)]),('장대음봉','파는 쪽이 하루 내내 이겼다',[(88,12,94,8)]),('도지','시가와 종가가 같다. 힘이 비겼다',[(50,51,88,12)]),
 ('망치형','내리던 중 긴 아래꼬리. 싼값에 사는 사람이 나왔다',[(96,74,98,68),(76,52,80,48),(50,58,60,8)]),('유성형','오르던 중 긴 위꼬리. 비싼 값에 파는 사람이 나왔다',[(6,28,32,2),(26,48,52,22),(50,42,94,40)]),('상승장악형','내리던 중 앞 음봉을 통째로 덮은 양봉',[(70,42,74,38),(34,82,86,30)]),
 ('하락장악형','오르던 중 앞 양봉을 통째로 덮은 음봉',[(32,60,64,28),(68,20,72,16)]),('적삼병','양봉 셋이 이어서 올랐다',[(8,34,38,4),(30,62,66,26),(56,92,96,52)]),('흑삼병','음봉 셋이 이어서 내렸다',[(92,64,96,60),(68,36,72,32),(40,8,44,4)]),
 ('샛별형','큰 음봉, 작은 봉, 큰 양봉. 바닥 신호로 가르친다',[(94,44,97,40),(26,30,36,18),(38,84,88,34)]),('석별형','큰 양봉, 작은 봉, 큰 음봉. 천장 신호로 가르친다',[(8,58,62,4),(74,70,82,64),(60,14,64,10)])]
cell=''.join(f'<div style="display:flex;gap:18px;width:404px;height:216px"><div class="fig" style="width:150px;height:150px;flex:none">{mini(g)}</div><div><h3 style="font-size:28px">{n}</h3><p style="font-size:24px;line-height:1.42;margin-top:4px">{t}</p></div></div>' for n,t,g in C)
slide('shapes',P2,'캔들 모양은 누가 이겼는지를 부르는 이름이다','<div style="display:flex;flex-wrap:wrap;gap:16px 26px;margin-top:34px">'+cell+'<div style="width:404px;height:196px;background:#FFE14D;border-radius:10px;padding:22px 24px;box-sizing:border-box"><h3 style="font-size:28px">외울 것은 세 가지</h3><p style="font-size:25px;line-height:1.45;color:#16181D;margin-top:6px">몸통이 얼마나 큰가<br>꼬리가 어느 쪽인가<br>앞에서 오르던 중인가</p></div></div>',
 '이름과 풀이는 국내에서 널리 쓰는 뜻을 옮긴 것. 통계에 쓴 정확한 조건은 저장소의 계산 코드에 있습니다',
 '''캔들 모양에는 이름이 많지만 외울 필요는 없습니다. 몸통의 크기, 꼬리의 방향, 그 앞에 오르던 중이었는지 내리던 중이었는지, 이 세 가지만 보면 이름을 몰라도 읽을 수 있습니다. 몸통이 크면 한쪽이 하루 내내 이긴 날이고, 꼬리가 길면 그쪽으로 갔다가 되밀린 날입니다. 망치형과 교수형처럼 생김새가 같아도 앞의 흐름에 따라 이름이 달라집니다. 바닥 신호나 천장 신호라고 적은 것은 교과서가 그렇게 가르친다는 뜻이고, 실제로 맞는지는 두 장 뒤에서 확인합니다.''')
# ── 같은 망치형, 반대 결말
H=[]
for c,t,ds in (('323410','2022-10-12',[('2022-08-01','8월'),('2022-09-01','9월'),('2022-10-04','10월'),('2022-11-01','11월')]),('352820','2022-05-20',[('2022-03-02','3월'),('2022-04-01','4월'),('2022-05-02','5월'),('2022-06-02','6월')])):
    z=daily(c); i=int(z['d'].searchsorted(pd.Timestamp(t))); d=z.iloc[i-52:i+22].reset_index(drop=True); g=z['c'][i+20]/z['o'][i+1]-1; k=Chart(d,824,560,vol=.15,right=104)
    k.grid([20000,25000,30000] if c=='323410' else [150000,200000,250000,300000]).dates([x for x in ds if pd.Timestamp(x[0])>=d['d'][0]]); k.shade(53,len(d)-1); k.candles().line(d['m20'],M20,3).volume(); k.ring(52,(d['h'][52]+d['l'][52])/2,30)
    k.at(52,d['l'][52],'망치형','k',dy=40); k.lab(k.x(63),k.top+6,'그 뒤 20일','',an='m'); H.append((c,d,k,g,z,i))
k=H[0][2]; d=H[0][1]; k.at(72,d['c'][72],f'+{H[0][3]*100:.0f}%','u',dx=-4,dy=-52,an='e'); 
k=H[1][2]; d=H[1][1]; j=k.i('2022-06-15'); k.at(j,d['c'][j],'하루 −24.9%','d',dx=-20,dy=-14,an='e'); k.at(72,d['l'][72],f'−{abs(H[1][3])*100:.0f}%','d',dx=8,dy=16,an='e')
slide('hammer',P2,'같은 망치형 뒤에 반대 결말이 온다','<div class="row" style="gap:48px;margin-top:28px">'+f'<div><h3>카카오뱅크, 2022년 10월 12일</h3>{H[0][2].html("카카오뱅크 2022년 7~11월 일봉. 10월 12일 망치형 뒤 하루 더 내렸다가 20거래일 뒤 34% 올랐다","margin-top:8px")}</div><div><h3>하이브, 2022년 5월 20일</h3>{H[1][2].html("하이브 2022년 3~6월 일봉. 5월 20일 망치형 뒤 옆으로 가다 6월 15일 하루에 24.9% 내렸다","margin-top:8px")}</div></div><p style="margin-top:18px">하이브는 6월 14일 저녁 방탄소년단이 단체 활동을 쉬겠다고 밝힌 다음 날 무너졌습니다. 캔들은 아직 나오지 않은 소식을 모릅니다.</p>',
 '망치형 다음 날 시가에 사서 20거래일 뒤 종가까지. '+SRC+', 데일리안·파이낸셜뉴스(2022.6.15)',
 '''두 종목 모두 한참 내리던 중에 교과서 그대로의 망치형이 나왔습니다. 왼쪽 카카오뱅크는 20거래일 뒤 34% 올랐고, 오른쪽 하이브는 32% 내렸습니다. 왼쪽도 편한 길은 아니었습니다. 바로 다음 날 6.8% 더 내려 망치형의 저가를 깼습니다. 저가에 손절을 걸었다면 팔고 나서 오르는 것을 지켜봤을 것입니다. 오른쪽은 3주 동안 버티다가 6월 14일 저녁 방탄소년단이 단체 활동을 쉬겠다고 밝힌 다음 날 하루에 24.87% 내렸습니다. 캔들이 틀린 것이 아니라, 캔들에는 아직 나오지 않은 소식이 들어 있지 않은 것입니다.''')
# ── 캔들 성적표
K=['장대양봉','유성형','장대음봉','샛별형','상승장악형','도지(상승 뒤)','망치형','도지(하락 뒤)','하락장악형','적삼병','흑삼병','석별형']; K=sorted(K,key=lambda k:sig['20일차이'][k])
W,Hh=1130,690; x0,sc=470,430; row=52; a='';t='';zx=x0+1.2*sc
a+=f'<path d="M{zx} 0V{row*12+6}" stroke="{INK}" stroke-width="3"/>'
for i,k_ in enumerate(K):
    v=sig['20일차이'][k_]; T=sig['t20'][k_]; y=i*row+8; hot=abs(T)>=3; w=abs(v)*sc; X=zx-w if v<0 else zx; a+=f'<rect x="{X:.1f}" y="{y}" width="{max(w,2):.1f}" height="34" fill="{INK if hot else "#B9B7AC"}"/>'
    t+=f'<p class="lab{" k" if hot else ""}" style="left:0;top:{y+2}px;font-size:26px">{k_}</p><p class="lab" style="left:215px;top:{y+4}px;width:150px;text-align:right">{int(sig["횟수"][k_]):,}번</p><p class="lab{" k" if hot else ""}" style="left:{X-110:.1f}px;top:{y+3}px;width:100px;text-align:right;font-size:26px">{sg(v)}</p>'
t+=f'<p class="lab" style="left:{zx-170}px;top:{row*12+14}px;width:340px;text-align:center">같은 날 모든 종목 평균 = 0</p>'
fig=f'<div class="fig" style="width:{W}px;height:{Hh}px;flex:none"><svg aria-label="캔들 모양 12가지의 20거래일 뒤 성적을 같은 날 모든 종목 평균과 견준 막대그림. 모두 0보다 작거나 0에 가깝다" style="position:absolute;left:0;top:0" width="{W}" height="{Hh}" viewBox="0 0 {W} {Hh}">{a}</svg>{t}</div>'
slide('candletest',P2,'확인: 캔들 모양만으로는 평균을 이기지 못했다','<div class="row" style="gap:56px;margin-top:30px">'+fig+'<div class="stack" style="gap:30px"><div><h3>읽는 법</h3><p style="font-size:26px;margin-top:6px">신호 다음 날 시가에 사서 20거래일 뒤까지 번 돈에서, 같은 날 모든 종목의 평균을 뺀 값(%포인트)입니다.</p></div><div><h3>사라는 모양도, 팔라는 모양도 비슷했다</h3><p style="font-size:26px;margin-top:6px">바닥 신호로 배우는 망치형과 샛별형도 평균보다 낮았습니다. 검은 막대 네 개만 우연으로 보기 어렵습니다.</p></div><div class="key" style="font-size:28px">캔들은 오늘 하루의 기록으로 읽고, 내일의 예고로 읽지 않습니다.</div></div></div>',
 SRC+'. '+CALC+'. 검은 막대는 t값이 3을 넘는 것',
 f'''앞에서 배운 모양 열두 가지를 2015년부터 2026년까지 코스피와 코스닥 전 종목에서 모두 찾아 세어 봤습니다. 신호가 나온 다음 날 시가에 사서 20거래일, 그러니까 한 달쯤 들고 있었다고 치고, 같은 날 아무 종목이나 골라 산 평균과 견줬습니다. 열두 가지 가운데 평균을 뚜렷이 이긴 모양은 하나도 없습니다. 가장 나쁜 것은 가장 힘차 보이는 장대양봉이었습니다. 미국 다우 종목으로 캔들을 시험한 뉴질랜드 매시대 연구도 같은 결론을 냈습니다. 주의할 점이 있습니다. 당일 종가에 살 수 있었다면 장대양봉의 손해는 {abs(M["당일종가"]["장대양봉"][0]):.1f}%포인트로 줄어 우연과 구별되지 않습니다. 다음 날 아침에 이미 비싸게 시작하기 때문입니다.''')
# ── 가격과 거래량 네 짝
q=M['네조합']; Q=[('가격↑ 거래량↑','오르면서 거래가 늘었다','교과서: 새로 사는 사람이 몰려 힘이 붙었다'),('가격↑ 거래량↓','오르는데 거래는 줄었다','교과서: 따라 사는 사람이 없어 힘이 약하다'),('가격↓ 거래량↑','내리면서 거래가 늘었다','교과서: 겁에 질려 판다. 바닥 근처에서 자주 보인다'),('가격↓ 거래량↓','내리는데 거래는 줄었다','교과서: 관심이 식어 흘러내린다')]
def cell(k_,h,s):
    v=q[k_]; hot=abs(v['t'])>=3; up='가격↑' in k_; vo='거래량↑' in k_
    g=''.join(f'<rect x="{18+i*30}" y="{(96-y-34) if up else y+10}" width="18" height="34" fill="{UP if up else DN}"/>' for i,y in enumerate((0,18,36,54)))+''.join(f'<rect x="{18+i*30}" y="{176-b}" width="18" height="{b}" fill="#8F8D83"/>' for i,b in enumerate((16,28,44,62) if vo else (56,42,28,16)))
    return f'<div class="card" style="width:832px;height:286px;flex-direction:row;gap:26px;padding:26px 30px;{"background:#FFE14D" if hot else ""}"><div class="fig" style="width:146px;height:180px;flex:none"><svg data-alt="decorative" style="position:absolute;left:0;top:0" width="146" height="180" viewBox="0 0 146 180">{g}</svg></div><div style="flex:1"><h3 style="font-size:32px">{h}</h3><p style="font-size:26px;margin-top:6px{";color:#16181D" if hot else ""}">{s}</p><div style="display:flex;gap:26px;align-items:baseline;margin-top:20px"><p class="big" style="font-size:72px;letter-spacing:-2px">{sg(v["ex"])}</p><p style="font-size:26px{";color:#16181D" if hot else ""}">20일 뒤 평균과의 차이(%포인트)<br>오른 비율 {v["up"]:.0f}%, 같은 날 전체 {v["upb"]:.0f}%</p></div></div></div>'
slide('volume',P2,'거래량은 그 움직임에 낀 사람 수를 보여 준다','<div style="display:flex;flex-wrap:wrap;gap:24px 32px;margin-top:30px">'+''.join(cell(*z) for z in Q)+'</div><p class="key" style="margin-top:26px">거래량은 방향을 맞히는 데 쓰기보다, 지금 얼마나 뜨거운지 재는 온도계로 씁니다.</p>',
 '5일 동안 5% 넘게 움직인 종목. 늘었다=5일 평균이 60일 평균의 2배 이상, 줄었다=1배 이하. '+SRC+', 작성자 계산',
 f'''가격만 보면 몇 명이 움직인 것인지 알 수 없습니다. 거래량은 그 움직임에 얼마나 많은 사람이 끼었는지를 알려 줍니다. 교과서는 오르면서 거래가 느는 왼쪽 위를 가장 좋은 짝으로 가르칩니다. 전 종목으로 세어 보니 결과는 반대였습니다. 가격과 거래량이 함께 뛴 종목은 다음 20일 동안 평균보다 {abs(q["가격↑ 거래량↑"]["ex"]):.1f}%포인트 못했고, 오른 비율도 38%로 같은 날 전체의 44%보다 낮았습니다. 사람이 몰린 만큼 이미 비싸진 것으로 해석할 수 있습니다. 미국에서는 거래량이 늘어난 주식이 다음 달 더 올랐다는 연구가 있어 시장마다 다릅니다. 나머지 세 칸은 평균과 거의 같습니다. 그러니 거래량은 방향을 맞히는 데 쓰기보다, 이 움직임이 얼마나 뜨거운지 재는 온도계로 쓰는 편이 낫습니다.''')
# ── 거래량이 터진 날
d=daily('086520','2023-05-15','2023-10-31'); k=Chart(d,1130,700,vol=.2,right=104); j=k.i('2023-07-26'); k.grid([100000,150000,200000,250000,300000]).dates([('2023-06-01','6월'),('2023-07-03','7월'),('2023-08-01','8월'),('2023-09-01','9월'),('2023-10-04','10월')]).candles().line(d['m20'],M20,3).volume(hot=(j,))
k.at(j,d['h'][j],'7월 26일 장중 고점','k',dx=20,dy=-6,an='s'); e=int(d['c'].size-1); lo=d['l'][j:].min(); k.at(e,lo,f'고점 대비 {lo/d["h"][j]*100-100:.0f}%'.replace('-','−'),'d',dx=2,dy=20,an='e'); k.t.append(f'<p class="lab k" style="left:{k.x(j)+16:.0f}px;top:{k.base-k.vh-12:.0f}px">거래대금 4조 1,361억원</p>')
v=sig.loc['거래량 5배 상승']
slide('climax',P2,'거래량이 터지며 뛴 날은 쫓아 사기 쉬운 날이다','<div class="row" style="gap:56px;margin-top:30px">'+k.html('에코프로 2023년 5~10월 일봉. 7월 26일 거래량이 터지며 긴 위꼬리를 남긴 뒤 10월 말까지 60% 내렸다')+f'<div class="stack" style="gap:28px"><div><h3>에코프로, 2023년 7월 26일</h3><p style="font-size:26px;margin-top:6px">장중 153만 9천원까지 올랐다가 122만 8천원에 마쳤습니다(당시 가격). 하루에 오르내린 폭이 40만원을 넘었습니다.</p></div><div class="card"><p class="big" style="font-size:96px">{sg(v["20일차이"])}<span style="color:#474C56">%p</span></p><p style="font-size:26px">거래량이 평소의 5배를 넘고 5% 이상 오른 날, 다음 날 샀다면 20일 뒤 평균과의 차이</p></div><p style="font-size:26px">모두 {int(v["횟수"]):,}번 가운데 20일 뒤 오른 것은 {v["오른비율"]:.0f}%였습니다. 같은 날 전체는 {v["같은날"]:.0f}%였습니다.</p></div></div>',
 '차트는 수정주가. '+SRC+'. '+CALC,
 f'''2023년 여름 에코프로의 차트입니다. 7월 26일 하루에 4조 원 넘게 거래되면서 장중 최고가를 찍었고, 긴 위꼬리를 남기고 내려왔습니다. 그 고점은 석 달 뒤까지 회복되지 않았고 10월 말에는 60% 아래에 있었습니다. 물론 이것은 유명한 한 가지 예일 뿐입니다. 그래서 전체를 세어 봤습니다. 거래량이 평소의 다섯 배를 넘으면서 5% 이상 오른 날은 6만 번 있었습니다. 다음 날 아침에 샀다면 20거래일 뒤 평균보다 {abs(v["20일차이"]):.1f}%포인트 못했습니다. t값은 −5.8로 우연으로 보기 어렵습니다. 당일 종가에 샀다고 해도 {abs(M["당일종가"]["거래량 5배 상승"][0]):.1f}%포인트 뒤졌습니다. 거래량이 터진 날은 사고 싶은 마음이 가장 커지는 날이고, 그래서 가장 조심할 날입니다.''')
# ── 매물대
d=daily('035420','2023-01-02','2024-12-30'); d2=d; lo,hi=d['l'].min(),d['h'].max(); nb=26; ed=np.linspace(lo,hi,nb+1); vp=np.zeros(nb)
for l,h,v_ in zip(d['l'],d['h'],d['v']):
    o_=np.clip(np.minimum(ed[1:],h)-np.maximum(ed[:-1],l),0,None); vp+=v_*(o_/o_.sum() if o_.sum()>0 else (ed[:-1]<=l)&(l<ed[1:]))
k=Chart(d,1130,690,vol=0,right=104); k.grid([160000,180000,200000,220000,240000]).dates([('2023-01-02','2023'),('2023-07-03','7월'),('2024-01-02','2024'),('2024-07-01','7월')]); k.candles(dim=True); top=np.argsort(vp)[::-1][:5]; m=vp.max()
for i in range(nb):
    y0,y1=k.y(ed[i+1]),k.y(ed[i]); w=vp[i]/m*330; k.a.append(f'<rect x="{k.x0}" y="{y0+2:.1f}" width="{w:.1f}" height="{y1-y0-4:.1f}" fill="{INK if i in top else "#8F8D83"}" opacity="{.92 if i in top else .55}"/>')
z0,z1=ed[min(top)],ed[max(top)+1]; k.lab(k.x0+350,k.y((z0+z1)/2)-20,f'가장 많이 거래된 {z0/1e4:.1f}만~{z1/1e4:.1f}만원','h')
rn=json.load(open(R+'out/robust.json'))['단위 저가']['1만원대 1000원 단위'][0]
slide('profile',P2,'매물대는 많이 거래된 가격을 눕혀서 보여 준다','<div class="row" style="gap:56px;margin-top:30px">'+k.html('NAVER 2023~2024년 일봉 위에 가격대별 거래량을 눕혀 그린 그림. 19만원 안팎에서 가장 많이 거래됐다')+f'<div class="stack" style="gap:30px"><div><h3>만드는 법</h3><p style="font-size:26px;margin-top:6px">날마다의 거래량을 그날 저가부터 고가까지 고르게 나눠 담고, 가격대별로 더합니다.</p></div><div><h3>읽는 법</h3><p style="font-size:26px;margin-top:6px">긴 막대는 산 사람이 많이 모인 가격입니다. 주가가 그 아래에 있으면 본전에 팔려는 사람이, 위에 있으면 지키려는 사람이 많다고 봅니다(해석).</p></div><div class="card"><p class="big" style="font-size:88px">{rn:.1f}배</p><p style="font-size:26px">1만원대 주식의 하루 저가가 1,000원 단위에 딱 멈춘 비율. 바로 옆 가격과 견준 값입니다. 딱 떨어지는 가격에는 실제로 주문이 몰립니다.</p></div></div></div>',
 'NAVER 2023년 1월~2024년 12월. 저가 통계는 2023년 2월 이후 전 종목. '+SRC+', 작성자 계산',
 f'''거래량 막대는 보통 날짜별로 세워서 그립니다. 이것을 가격별로 눕혀서 그리면 어느 가격에서 가장 많이 사고팔았는지가 보입니다. 이것을 매물대라고 부릅니다. 네이버는 2023년과 2024년 두 해 동안 {z0/1e4:.0f}만 원 안팎에서 가장 많이 거래됐습니다. 이런 가격대를 지날 때는 움직임이 느려지기 쉽다고 해석합니다. 다만 하루 안의 정확한 거래 가격은 일봉에 없으므로 고르게 나눠 담은 어림값입니다. 사람들이 특정 가격에 몰린다는 증거는 다른 곳에서 더 분명하게 보입니다. 1만원대 주식의 하루 저가를 모두 모아 보면 1만 1천 원, 1만 2천 원처럼 딱 떨어지는 가격에서 멈춘 비율이 바로 옆 가격의 {rn:.1f}배입니다.''')
