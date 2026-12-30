import os; KRX=os.environ.get('KRX','krx').rstrip('/')   # 시세 저장소 두 개를 내려받은 폴더
from lib import *
import glob,json
d=pd.concat([pd.read_csv(f,encoding='utf-8-sig') for f in sorted(glob.glob(KRX+'/fdr_krx_data_cache/data/index/year_ks11/*.csv'))]); d['Date']=pd.to_datetime(d['Date']); d=d.drop_duplicates('Date').set_index('Date').sort_index()
q=lambda k,f:getattr(d[k].resample('W-FRI'),f)()
w=pd.DataFrame({'o':q('Open','first'),'h':q('High','max'),'l':q('Low','min'),'c':q('Close','last'),'v':q('Volume','sum')}).dropna(); w=w[w['o']>0].reset_index().rename(columns={'Date':'d'}); w['m40']=w['c'].rolling(40).mean(); w=w[w['d']>='2019-01-01'].reset_index(drop=True); last=float(d['Close'].iloc[-1]); assert d.index[-1]==pd.Timestamp('2026-12-29')
k=Chart(w,1920,632,vol=.12,right=210,left=112,top=60,bottom=10,log=True,lo=1300,hi=11000,night=True); k.grid([2000,4000,8000],fmt=lambda p:f'{p:,.0f}'); k.candles().line(w['m40'],'#FFE14D',4).volume(); k.dot(len(w)-1,last,10,'#FFE14D')
i=int(w['h'].argmax()); k.at(i,w['h'][i],f'{w["h"][i]:,.0f}','k',dx=-14,dy=-10,an='e'); k.lab(k.x1+10,k.y(last)-14,f'{last:,.0f}','k')
s=f'''<section id="cover" class="night" lang="ko" data-transition="fade">
<div style="position:absolute;left:0;top:0;width:1920px;height:632px">{k.html('코스피 2019년부터 2026년 12월 29일까지 주봉과 40주 이동평균선')}</div>
<p class="eye">2026년 12월 · 코스피와 코스닥 일봉 기준</p>
<div style="flex:1"></div>
<h1>차트 읽기 강의</h1>
<p style="font-size:52px;line-height:1.3;font-weight:700;color:#FFE14D;margin-top:8px">그림에서 계획까지</p>
<p style="font-size:30px;line-height:1.5;width:1500px;margin-top:20px">가격, 거래량, 자리, 변동폭을 정해진 순서로 읽고, 널리 쓰는 신호를 한국 전 종목 시세로 확인합니다.</p>
<p class="src">배경은 코스피 주봉과 40주 이동평균선, 2019년 1월~2026년 12월 29일. {SRC}</p>
<aside>안녕하세요. 오늘은 주식 차트를 읽는 법을 처음부터 끝까지 한 번에 다룹니다. 앞부분에서는 화면에 무엇이 그려져 있는지 배우고, 가운데에서는 추세와 자리, 모양, 보조지표를 읽습니다. 마지막에는 실제 차트 세 장을 순서대로 읽고 계획까지 세워 봅니다. 중간중간 널리 알려진 신호가 정말 통했는지 2015년부터 2026년까지 코스피와 코스닥 전 종목 시세로 확인한 결과를 함께 보여 드립니다. 뒤에 보이는 그림은 코스피의 지난 8년입니다. 2026년 6월에 {w["h"][i]:,.0f}까지 올랐다가 12월 29일 {last:,.0f}으로 내려왔습니다. 이 강의는 공부용이고 특정 종목을 사거나 팔라는 뜻이 아닙니다.</aside>
</section>
'''
open(OUT+'cover.html','w',encoding='utf-8').write(s)
J=json.load(open(DECK+'deck.json')); J['order']=ORDER; J['cover']='cover'
J['sections']={'s0':{'description':'결론 세 가지와 읽는 순서를 먼저 밝힌다','start':'cover'},'s1':{'description':'1부 화면 읽기. 캔들, 시간 단위, 눈금, 수정주가, 종가의 기준','start':'parts'},'s2':{'description':'2부 캔들과 거래량. 이름과 뜻, 전 종목으로 확인한 성적, 매물대','start':'shapes'},'s3':{'description':'3부 추세와 자리. 고점과 저점, 이동평균선, 지지와 저항, 추세선, 돌파, 갭','start':'trend'},'s4':{'description':'4부 차트 모양. 이중바닥과 머리어깨, 목표가 시험, 진짜 차트 찾기','start':'families'},'s5':{'description':'5부 보조지표. 지표끼리 닮은 정도, RSI, MACD, 볼린저밴드, 변동폭과 ATR','start':'indic'},'s6':{'description':'6부 순서대로 읽기. 일곱 줄 표와 실제 차트 연습 세 문제','start':'market'},'s7':{'description':'7부 얼마나 믿을까. 신호 38개의 성적, 연구, 실수, 연습 계획, 방법과 출처','start':'all'}}
json.dump(J,open(DECK+'deck.json','w',encoding='utf-8'),ensure_ascii=False)
