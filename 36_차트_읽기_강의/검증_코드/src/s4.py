from lib import *
import json
P4=PARTS[4]; LV=json.load(open(R+'out/level.json')); sig=pd.read_csv(R+'out/signals.csv').set_index('신호'); PT=pickle.load(open(R+'data/pat.pkl','rb'))
sg=lambda v,n=1:('+' if round(v,n)>0 else '−' if round(v,n)<0 else '')+f'{abs(v):.{n}f}'
# ── 모양 여덟 가지(그림은 설명용)
def sk(pts,base,arrow,extra=''):
    f=lambda x,y:(x*3.3+10,160-y*1.5); q=[f(*p) for p in pts]; a=f'<path d="M'+'L'.join(f'{x:.0f} {y:.0f}' for x,y in q)+f'" fill="none" stroke="{INK}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/>'
    for (x0,y0,x1,y1) in base: (a0,b0),(a1,b1)=f(x0,y0),f(x1,y1); a+=f'<path d="M{a0:.0f} {b0:.0f}L{a1:.0f} {b1:.0f}" stroke="#C77A00" stroke-width="5" stroke-dasharray="12 9" fill="none"/>'
    (x0,y0),(x1,y1)=f(*pts[-1]),f(*arrow); c=UP if arrow[1]>pts[-1][1] else DN; t=np.arctan2(y1-y0,x1-x0); a+=f'<path d="M{x0:.0f} {y0:.0f}L{x1:.0f} {y1:.0f}M{x1:.0f} {y1:.0f}L{x1-20*np.cos(t-.5):.0f} {y1-20*np.sin(t-.5):.0f}M{x1:.0f} {y1:.0f}L{x1-20*np.cos(t+.5):.0f} {y1-20*np.sin(t+.5):.0f}" stroke="{c}" stroke-width="7" stroke-linecap="round" fill="none"/>'
    return f'<div class="fig" style="width:350px;height:172px"><svg data-alt="decorative" style="position:absolute;left:0;top:0" width="350" height="172" viewBox="0 0 350 172">{a}</svg></div>'
F=[('이중바닥','두 번 멈춘 뒤 가운데 꼭지를 넘는다',sk([(0,95),(22,20),(42,62),(62,22),(80,62)],[(30,62,96,62)],(98,92))),('역머리어깨','가운데 바닥이 가장 깊다',sk([(0,90),(14,40),(26,62),(44,12),(60,62),(72,38),(84,62)],[(18,62,98,62)],(99,92))),
   ('이중천장','두 번 막힌 뒤 가운데 바닥을 깬다',sk([(0,8),(22,84),(42,42),(62,82),(80,42)],[(30,42,96,42)],(98,12))),('머리어깨','가운데 꼭지가 가장 높다',sk([(0,12),(14,62),(26,40),(44,92),(60,40),(72,64),(84,40)],[(18,40,98,40)],(99,10))),
   ('박스','위아래가 막힌 채 옆으로 간다',sk([(0,30),(12,64),(24,34),(38,64),(52,34),(66,64),(74,44),(82,64)],[(6,64,96,64),(6,34,90,34)],(98,92))),('삼각수렴','고점은 낮아지고 저점은 높아진다',sk([(0,18),(12,86),(26,28),(40,72),(54,38),(66,62),(76,48),(82,57)],[(12,86,92,52),(26,28,92,53)],(98,88))),
   ('깃발','급하게 오른 뒤 비스듬히 쉰다',sk([(0,6),(26,80),(36,62),(46,74),(56,54),(66,66),(74,50),(80,60)],[(26,82,84,58),(36,60,88,38)],(98,94))),('컵과 손잡이','둥글게 회복하고 짧게 눌린다',sk([(0,74),(10,46),(24,26),(38,24),(52,34),(64,58),(70,72),(78,60),(86,72)],[(0,74,98,74)],(99,96)))]
card=lambda n,t,g:f'<div style="width:400px"><h3 style="font-size:30px">{n}</h3>{g}<p style="font-size:24px;line-height:1.4;margin-top:4px">{t}</p></div>'
slide('families',P4,'모양은 되돌림형과 이어짐형으로 나뉜다','<div style="display:flex;gap:18px;align-items:center;margin-top:24px"><p class="key" style="width:170px;padding:10px 0;text-align:center;font-size:26px">되돌림형</p><p style="font-size:26px">앞선 흐름이 끝나고 방향이 바뀐다고 가르치는 모양</p></div><div style="display:flex;gap:32px;margin-top:14px">'+''.join(card(*z) for z in F[:4])+'</div><div style="display:flex;gap:18px;align-items:center;margin-top:22px"><p class="key" style="width:170px;padding:10px 0;text-align:center;font-size:26px">이어짐형</p><p style="font-size:26px">잠시 쉬었다가 앞선 방향으로 다시 간다고 가르치는 모양</p></div><div style="display:flex;gap:32px;margin-top:14px">'+''.join(card(*z) for z in F[4:])+'</div>',
 '설명용 그림. 점선이 기준선입니다. 종가가 기준선을 넘어야 모양이 완성됩니다',
 '''차트 모양은 크게 두 무리입니다. 위 네 가지는 지금까지의 흐름이 끝나고 방향이 바뀐다고 가르치는 되돌림형이고, 아래 네 가지는 잠시 쉬었다가 가던 방향으로 다시 간다고 가르치는 이어짐형입니다. 모양이 생기는 까닭은 사람들이 같은 가격을 기억하기 때문이라고 설명합니다. 지난번에 못 산 사람, 지난번에 물린 사람이 그 가격에서 다시 움직인다는 것이지요. 어떤 모양이든 읽는 법은 같습니다. 주황색 점선으로 그린 기준선이 어디인지 찾고, 종가가 그 선을 넘을 때까지는 아직 모양이 아니라고 봅니다. 절반쯤 그려진 모양을 보고 미리 사는 것이 가장 흔한 실수입니다.''')
# ── 이중바닥
def pat(c,t): 
    _,G=panel(); P,_g=panel(); ix=_g[c]; T=DAYS.searchsorted(pd.Timestamp(t)); i=int(np.searchsorted(P['t'].to_numpy()[ix],T)); inf,ii,*_=PT[c]; z=inf[list(ii).index(i)]; dt=lambda k:DAYS[P['t'].to_numpy()[ix[int(k)]]]; return z,dt
L=[]
for c,t,a,b,gr,ds,ttl in (('006400','2020-01-10','2019-08-01','2020-02-21',[220000,260000,300000,340000],[('2019-09-02','9월'),('2019-10-01','10월'),('2019-11-01','11월'),('2019-12-02','12월'),('2020-01-02','1월'),('2020-02-03','2월')],'삼성SDI, 2020년 1월 10일'),('051900','2018-10-01','2018-06-01','2018-11-15',[1100000,1200000,1300000,1400000,1500000],[('2018-07-02','7월'),('2018-08-01','8월'),('2018-09-03','9월'),('2018-10-01','10월'),('2018-11-01','11월')],'LG생활건강, 2018년 10월 1일')):
    z,dt=pat(c,t); d=daily(c,a,b); k=Chart(d,824,580,vol=.13,right=112); j=k.i(t); b1,pk,b2=[k.i(dt(z[q])) for q in(0,1,2)]; nl,lo=z[3],z[4]; tg=nl+(nl-lo)
    k.grid(gr).dates(ds).candles().volume(hot=(j,)); k.hline(nl,M20,4,'12 8',a=max(b1-6,0)); k.hline(lo,DN,3,'5 7',a=(j if c=='006400' else 0)); 
    if tg<k.hi: k.hline(tg,UP,3,'5 7',a=j)
    k.num(b1,d['l'][b1],1,dy=40); k.num(b2,d['l'][b2],2,dy=40); k.num(pk,d['h'][pk],3,dy=-40); k.num(j,d['h'][j],4,dx=-34,dy=-22); r=d['c'][j+20]/d['o'][j+1]-1; L.append((ttl,k,r,d,j,nl,lo,tg))
k,d,j=L[0][1],L[0][3],L[0][4]; k.lab(k.x0+4,k.y(L[0][7])-34,f'목표가 {L[0][7]/1e4:.1f}만','u'); k.a.append(f'<path d="M{k.x0+190} {k.y(L[0][7]):.1f}H{k.x(j):.1f}" stroke="{UP}" stroke-width="2" stroke-dasharray="3 8" fill="none"/>'); k.at(j+20,d['c'][j+20],f'20일 뒤 {sg(L[0][2]*100,0)}%','u',dx=-30,dy=-40,an='e'); k.lab(k.x1-4,k.y(L[0][6])+6,'무효 가격','d','e')
k,d,j=L[1][1],L[1][3],L[1][4]; k.at(j+20,d['c'][j+20],f'20일 뒤 {sg(L[1][2]*100,0)}%','d',dx=-26,dy=44,an='e') if False else k.lab(k.x1-4,k.y(1035000),f'20일 뒤 {sg(L[1][2]*100,0)}%','d','e'); k.lab(k.x0+4,k.y(L[1][6])+6,'무효 가격','d'); k.lab(k.x1-4,k.y(L[1][7])-34,f'목표가 {L[1][7]/1e4:.0f}만','u','e')
slide('dbottom',P4,'이중바닥은 네 점을 찾아 읽는다','<div class="row" style="gap:48px;margin-top:26px">'+''.join(f'<div><h3>{t}</h3>{k.html(t+" 이중바닥과 그 뒤의 일봉","margin-top:8px")}</div>' for t,k,*_ in L)+'</div><p style="margin-top:14px;font-size:27px">1 첫 바닥, 2 둘째 바닥, 3 가운데 꼭지(넥라인), 4 종가로 넘은 날. 목표가는 넥라인에 모양의 높이를 더한 값입니다.</p>',
 '두 예 모두 같은 규칙으로 기계가 찾은 것. '+SRC,
 f'''이중바닥은 알파벳 W처럼 생긴 모양입니다. 네 점을 차례로 찾으면 됩니다. 첫 바닥, 그와 비슷한 값의 둘째 바닥, 그 사이의 꼭지, 그리고 종가가 그 꼭지를 넘은 날입니다. 가운데 꼭지의 높이를 넥라인이라고 부릅니다. 목표가는 넥라인에서 바닥까지의 높이만큼 위로 더해서 정합니다. 낮은 쪽 바닥을 깨면 이 모양은 틀린 것이므로 무효 가격으로 둡니다. 왼쪽 삼성SDI는 2020년 1월 10일에 넥라인을 넘고 20일 뒤 {L[0][2]*100:.0f}% 올랐습니다. 오른쪽 LG생활건강은 2018년 10월 1일 똑같은 조건을 채웠지만 곧바로 무너져 20일 뒤 {abs(L[1][2]*100):.0f}% 내렸습니다. 완성된 날의 그림만 보면 둘 다 교과서에 실릴 만합니다. 그래서 목표가보다 무효 가격이 먼저입니다.''')
# ── 머리어깨
L=[]
for c,t,a,b,gr,ds,ttl in (('271560','2018-08-03','2018-02-01','2018-10-12',[100000,120000,140000,160000],[('2018-03-02','3월'),('2018-05-02','5월'),('2018-07-02','7월'),('2018-09-03','9월')],'오리온, 2018년 8월 3일'),('011790','2024-05-17','2023-12-01','2024-06-28',[80000,120000,160000],[('2024-01-02','1월'),('2024-03-04','3월'),('2024-05-02','5월'),('2024-06-03','6월')],'SKC, 2024년 5월 17일')):
    z,dt=pat(c,t); d=daily(c,a,b); k=Chart(d,824,580,vol=.13,right=112); j=k.i(t); s1,n1,hd,n2,s3=[k.i(dt(z[q])) for q in range(5)]; k.grid(gr).dates(ds).candles().volume(hot=(j,)); y1,y2=d['l'][n1],d['l'][n2]; sl=(y2-y1)/(n2-n1); k.seg([(max(s1-8,0),y1+sl*(max(s1-8,0)-n1)),(min(j+22,len(d)-1),y1+sl*(min(j+22,len(d)-1)-n1))],M20,4,'12 8')
    for i,n in ((s1,'왼쪽 어깨'),(hd,'머리'),(s3,'오른쪽 어깨')):
        X=k.x(i)+(76 if c=='271560' and n=='오른쪽 어깨' else 2 if n=='오른쪽 어깨' else -16 if c=='011790' and n=='왼쪽 어깨' else 0); W=24*len(n.replace(' ',''))+16; k.t.append(f'<p class="lab k" style="left:{X-W/2:.0f}px;top:{k.y(d["h"][i])-(34 if c=="271560" and n=="오른쪽 어깨" else 40):.0f}px;width:{W}px;text-align:center;background:#FAFAF6">{n}</p>')
    k.ring(j,d['c'][j],24,DN); r=d['c'][j+20]/d['o'][j+1]-1; L.append((ttl,k,r,d,j,s3,y1+sl*(j-n1)))
k,d,j=L[0][1],L[0][3],L[0][4]; k.lab(k.x(j)+34,k.y(L[0][6])-54,'넥라인 깨짐','d'); k.lab(k.x(j)+6,k.y(106000),f'20일 뒤 {sg(L[0][2]*100,0)}%','d','e')
k,d,j=L[1][1],L[1][3],L[1][4]; k.lab(k.x(j)-34,k.y(L[1][6])+34,'넥라인 깨짐','d','e'); k.at(j+20,d['c'][j+20],f'20일 뒤 {sg(L[1][2]*100,0)}%','u',dx=-22,dy=-30,an='e')
v=sig.loc['머리어깨 이탈']
slide('hs',P4,'머리어깨는 넥라인이 깨질 때 완성된다','<div class="row" style="gap:48px;margin-top:26px">'+''.join(f'<div><h3>{t}</h3>{k.html(t+" 머리어깨 모양과 그 뒤의 일봉","margin-top:8px")}</div>' for t,k,*_ in L)+f'</div><p style="margin-top:14px;font-size:27px">무효 가격은 오른쪽 어깨의 꼭지입니다. 전 종목에서 {int(v["횟수"]):,}번 나왔고, 20일 뒤 성적은 같은 날 평균과 {sg(v["20일차이"])}%포인트 차이였습니다.</p>',
 '두 예 모두 같은 규칙으로 기계가 찾은 것. '+SRC+'. '+CALC,
 f'''머리어깨는 꼭지가 세 개인 모양입니다. 가운데가 가장 높고 양쪽이 비슷합니다. 세 꼭지 사이의 두 바닥을 이은 선이 넥라인이고, 종가가 그 아래로 내려가야 모양이 완성됩니다. 왼쪽 오리온은 넥라인을 깬 뒤 20일 만에 {abs(L[0][2]*100):.0f}% 내려서 교과서대로 움직였습니다. 오른쪽 SKC는 넥라인을 하루 깬 뒤 바로 되돌아와 20일 만에 {L[1][2]*100:.0f}% 올랐습니다. 천장 신호를 믿고 판 사람은 가장 아픈 자리에서 판 셈입니다. 전 종목에서 이 모양을 {int(v["횟수"]):,}번 찾아 세어 봤는데, 그 뒤 성적은 같은 날 아무 종목과 차이가 없었습니다. 가진 종목에서 이 모양이 나오면 무조건 파는 것이 아니라, 오른쪽 어깨 꼭지를 다시 넘으면 틀렸다고 보고 다시 생각하는 식으로 씁니다.''')
# ── 모양의 목표가 시험
g=LV['목표']; K=[('이중바닥 돌파','이중바닥'),('역머리어깨 돌파','역머리어깨'),('이중천장 이탈','이중천장'),('머리어깨 이탈','머리어깨')]; W,Hh=1130,670; a='';t=''; B=560; sc=7.6
for p in (0,20,40,60): a+=f'<path d="M70 {B-p*sc:.0f}H{W}" stroke="#E4E2D9" stroke-width="2"/>'; t+=f'<p class="lab" style="left:0;top:{B-p*sc-15:.0f}px;width:58px;text-align:right">{p}%</p>'
for i,(q,n) in enumerate(K):
    x=120+i*255; m,o=g[q]['모양'][0],g[q]['아무종목'][0]
    for e,(v_,c) in enumerate(((m,INK),(o,'#B9B7AC'))): a+=f'<rect x="{x+e*92}" y="{B-v_*sc:.1f}" width="84" height="{v_*sc:.1f}" fill="{c}"/>'; t+=f'<p class="lab k" style="left:{x+e*92}px;top:{B-v_*sc-40:.0f}px;width:84px;text-align:center;font-size:28px">{v_:.0f}%</p>'
    t+=f'<p class="lab k" style="left:{x-40}px;top:{B+14}px;width:256px;text-align:center;font-size:28px">{n}</p><p class="lab" style="left:{x-40}px;top:{B+52}px;width:256px;text-align:center">{g[q]["n"]:,}번</p>'
fig=f'<div class="fig" style="width:{W}px;height:{Hh}px;flex:none"><svg aria-label="네 가지 모양이 목표가에 먼저 닿은 비율과, 같은 날 아무 종목에 같은 폭을 댔을 때의 비율. 두 막대가 거의 같다" style="position:absolute;left:0;top:0" width="{W}" height="{Hh}" viewBox="0 0 {W} {Hh}">{a}</svg>{t}</div>'
key='<div style="display:flex;gap:28px;align-items:center"><div style="width:30px;height:30px;background:#16181D"></div><p style="font-size:26px">모양이 나온 종목</p><div style="width:30px;height:30px;background:#B9B7AC"></div><p style="font-size:26px">아무 종목</p></div>'
slide('shapetest',P4,'확인: 목표가에 닿는 비율은 아무 종목과 비슷했다','<div class="row" style="gap:56px;margin-top:30px">'+fig+f'<div class="stack" style="gap:28px">{key}<div><h3>시험한 방법</h3><p style="font-size:26px;margin-top:6px">완성된 다음 날 시가에 들어가 60일 안에 목표가와 무효 가격 가운데 어디에 먼저 닿는지 봅니다. 같은 날 아무 종목에도 같은 폭을 대 봅니다.</p></div><div><h3>목표가에 닿는 것은 모양 덕이 아니다</h3><p style="font-size:26px;margin-top:6px">이중바닥은 56%가 목표가에 닿아 믿음직해 보입니다. 아무 종목도 57%가 같은 폭만큼 움직였습니다.</p></div></div></div>',
 SRC+'. '+CALC,
 f'''모양이 나오면 정말 목표가까지 갈까요. 이중바닥은 완성된 뒤 56%가 무효 가격보다 목표가에 먼저 닿았습니다. 이 숫자만 보면 쓸 만해 보입니다. 그런데 같은 날 아무 종목이나 골라 똑같은 폭의 목표가와 무효 가격을 대 보면 57%가 목표에 닿습니다. 목표가가 무효 가격보다 가깝기 때문에 생기는 비율이지 모양의 힘이 아닙니다. 네 가지 모양 모두 두 막대가 거의 같습니다. 역머리어깨가 3%포인트쯤 높지만 횟수가 1,400번이라 우연일 수 있습니다. 미국 자료를 오래 모은 토머스 불코스키도 이중바닥의 실패율이 5%만 오르면 성공으로 칠 때는 12%지만 30%를 기준으로 하면 절반이라고 적었습니다. 성공률 숫자를 볼 때는 무엇과 견줬는지를 꼭 물어야 합니다.''')
# ── 진짜 찾기
rng=np.random.default_rng(20261230); src=daily('005380','2024-02-01','2024-08-30'); o,h,l,c=[src[z].to_numpy() for z in 'ohlc']; pc=np.r_[o[0],c[:-1]]; A=np.stack([o/pc,h/pc,l/pc,c/pc],1); v=src['v'].to_numpy()
def fake(seed):
    r=np.random.default_rng(seed); q=r.permutation(len(A)); B=A[q]; p=pc[0]; O=[]
    for w in B: O.append(p*w); p*=w[3]
    O=np.array(O); return pd.DataFrame(dict(d=src['d'],o=O[:,0],h=O[:,1],l=O[:,2],c=O[:,3],v=v[q]))
S=[fake(11),fake(29),src,fake(50)]
def panel4(ans):
    H=''
    for n,(x,nm) in enumerate(zip(S,'가나다라')):
        k=Chart(x,824,308,vol=.16,right=8,bottom=8,top=6); k.candles().volume(); real=nm=='다'; st='background:#FFE14D' if ans and real else 'background:#EFEEE7'
        H+=f'<div style="width:824px;height:312px;{st};border-radius:10px;overflow:hidden" class="fig">{k.html("퀴즈 차트 "+nm)}<p class="num" style="position:absolute;left:16px;top:14px;width:48px;height:48px;border-radius:24px;line-height:48px;font-size:28px">{nm}</p>'+(f'<p class="lab k" style="left:72px;top:16px;font-size:28px;padding:6px 12px 6px 6px;{st}">{"진짜: 현대차 2024년 2~8월" if real else "가짜: 하루하루의 순서를 섞음"}</p>' if ans else '')+'</div>'
    return f'<div style="display:flex;flex-wrap:wrap;gap:20px 48px;margin-top:22px">{H}</div>'
slide('quiz',P4,'넷 가운데 진짜 차트는 하나다',panel4(False),'한 장은 실제 종목의 일곱 달 일봉이고, 세 장은 같은 날들의 순서를 마구 섞은 것입니다',
 '''잠깐 쉬어 가는 문제입니다. 네 장 가운데 실제 주가는 한 장뿐입니다. 나머지 세 장은 그 종목의 하루하루 움직임을 카드처럼 섞어서 다시 이어 붙인 것입니다. 하루의 오름폭과 내림폭, 꼬리 길이는 네 장이 모두 같고 순서만 다릅니다. 가짜 차트에서도 이중바닥이나 추세선이 보이는지 찾아보세요. 30초 드리겠습니다. 어느 것이 진짜라고 생각하는지 손을 들어 보겠습니다.''')
slide('quizans',P4,'섞어 만든 차트에도 추세와 모양이 보인다',panel4(True),'섞은 차트: 현대차 2024년 2~8월의 하루 움직임 143개를 무작위로 다시 이은 것. '+SRC+'. 하산호지치·로·비올라(2010)'.replace('143',str(len(src))),
 '''정답은 다입니다. 현대차의 2024년 2월부터 8월까지입니다. 가짜 세 장에도 그럴듯한 추세와 바닥, 돌파가 보였을 것입니다. 순서를 섞었으니 그 모양에는 아무 뜻이 없습니다. 사람의 눈은 무늬를 찾는 데 워낙 뛰어나서 없는 무늬도 찾아냅니다. 그렇다고 진짜와 가짜가 똑같다는 말은 아닙니다. MIT의 앤드루 로와 동료들이 온라인 게임으로 실험했더니, 사람들은 정답을 바로바로 알려 주면 진짜 시세와 섞은 시세를 우연보다 잘 구별했습니다. 진짜 시세에는 크게 출렁인 날이 몰려 있기 때문으로 보입니다. 연습하면 차트에서 읽히는 것이 분명히 있지만, 그것이 방향은 아닐 수 있다는 점을 다음 부에서 확인합니다.''')
