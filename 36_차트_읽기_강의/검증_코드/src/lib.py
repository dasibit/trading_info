"""실제 시세로 슬라이드용 차트를 그리는 도구. 선과 막대는 svg, 글자는 모두 위에 얹은 <p>"""
import numpy as np, pandas as pd, pickle, html, os, re
R=os.environ.get('CHART_HOME','.').rstrip('/')+'/'; D=pickle.load(open(R+'data/meta.pkl','rb')); DAYS=pd.DatetimeIndex(D['days']); _P=None
UP,DN,INK,SOFT,LINE,MARK,M20,M60,M200='#CC2036','#1D58C6','#16181D','#474C56','#D6D4CA','#FFE14D','#C77A00','#1C8A5B','#6847BC'
def panel():
    global _P
    if _P is None:
        _P=pd.read_parquet(R+'data/panel.parquet'); _P=(_P,{c:i for c,i in _P.groupby('Code').indices.items()})
    return _P
def daily(code,a=None,b=None,raw=False,ma=(5,20,60,120,200)):
    P,G=panel(); x=P.iloc[G[code]]; d=pd.DataFrame({'d':DAYS[x['t']],'o':x['Open' if raw else 'aO'],'h':x['High' if raw else 'aH'],'l':x['Low' if raw else 'aL'],'c':x['Close' if raw else 'aC'],'v':x['Volume'],'amt':x['Amount'],'hal':x['hal'],'rc':x['Close']}).reset_index(drop=True)
    d=d[~d['hal']].reset_index(drop=True)   # 거래정지일은 그리지 않는다
    for m in ma: d[f'm{m}']=d['c'].rolling(m).mean()
    p=d['c'].shift(1); tr=np.maximum(d['h'],p)-np.minimum(d['l'],p); d['atr']=(tr/p).rolling(14).mean()
    return cut(d,a,b)
def cut(d,a,b): return d[(d['d']>=(a or '1900'))&(d['d']<=(b or '2100'))].reset_index(drop=True)
def weekly(code,a=None,b=None,rule='W-FRI',ma=(10,20,30,40)):
    d=daily(code,ma=()).set_index('d'); w=pd.DataFrame({'o':d['o'].resample(rule).first(),'h':d['h'].resample(rule).max(),'l':d['l'].resample(rule).min(),'c':d['c'].resample(rule).last(),'v':d['v'].resample(rule).sum()}).dropna().reset_index()
    for m in ma: w[f'm{m}']=w['c'].rolling(m).mean()
    return cut(w,a,b)
def won(p,u=''):
    p=float(p)
    if p>=1e6: s=f'{p/1e4:,.1f}'.rstrip('0').rstrip('.')+'만'
    elif p>=1e5 and round(p)%1000==0 and u!='x': s=f'{p/1e4:,.1f}'.rstrip('0').rstrip('.')+'만'
    else: s=f'{p:,.0f}'
    return s
f1=lambda v:f'{v:.1f}'.rstrip('0').rstrip('.') if '.' in f'{v:.1f}' else f'{v:.0f}'
class Chart:
    """w×h 상자. 오른쪽에 가격 축, 아래에 날짜. vol: 거래량 칸의 높이 비율"""
    def __init__(s,d,w,h,vol=.17,right=96,top=14,left=6,bottom=40,lo=None,hi=None,log=False,extra=0,night=False,axis=True):
        s.d,s.w,s.h,s.night=d,w,h,night; s.n=len(d)+extra; s.x0,s.x1=left,w-right; s.top=top; s.base=h-bottom; s.vh=(s.base-top)*vol; s.pb=s.base-(s.vh+16 if vol else 0); s.log=log
        L,H=(d['l'].min() if lo is None else lo),(d['h'].max() if hi is None else hi); m=0 if lo is not None and hi is not None else (H-L)*.04
        s.lo,s.hi=(L-m if lo is None else L),(H+m if hi is None else H)
        if log: s.lo=max(s.lo,d['l'].min()*.9)
        s.a=[]; s.t=[]; s.bw=(s.x1-s.x0)/s.n; s.vol=vol
    def x(s,i): return s.x0+(i+.5)*s.bw
    def y(s,p):
        q=(np.log(p)-np.log(s.lo))/(np.log(s.hi)-np.log(s.lo)) if s.log else (p-s.lo)/(s.hi-s.lo); return s.pb-q*(s.pb-s.top)
    def i(s,dt): return int(s.d['d'].searchsorted(pd.Timestamp(dt)))
    def grid(s,ticks,fmt=won,cls=''):
        c='#33363F' if s.night else '#E4E2D9'
        for p in ticks:
            y=s.y(p); s.a.append(f'<path d="M{s.x0} {f1(y)}H{f1(s.x1)}" stroke="{c}" stroke-width="2"/>'); s.lab(s.x1+10,y-14,fmt(p),cls)
        return s
    def dates(s,L):
        for i,t in L:
            i=s.i(i) if isinstance(i,str) else i; x=s.x(i); s.a.append(f'<path d="M{f1(x)} {f1(s.base)}v8" stroke="{"#5B606B" if s.night else "#A9A79C"}" stroke-width="2"/>'); s.lab(x,s.base+10,t,'',an='m')
        return s
    def candles(s,a=0,b=None,dim=False):
        d=s.d.iloc[a:b]; w=max(s.bw*.68,1.2); u=[];v=[];ub=[];vb=[]
        for k,(o,h,l,c) in enumerate(zip(d['o'],d['h'],d['l'],d['c'])):
            X=s.x(a+k); y1,y2=s.y(max(o,c)),s.y(min(o,c)); H=max(y2-y1,1.6); q=c>=o; (u if q else v).append(f'M{f1(X)} {f1(s.y(h))}V{f1(s.y(l))}'); (ub if q else vb).append(f'M{f1(X-w/2)} {f1(y1)}h{f1(w)}v{f1(H)}h-{f1(w)}z')
        U,V=(('#FF7D89','#8FB4FF') if s.night else (UP,DN)); lw=f1(min(max(s.bw*.16,1.2),4)); op=' opacity=".35"' if dim else ''
        s.a.append(f'<g{op}><path d="{"".join(u)}" stroke="{U}" stroke-width="{lw}" fill="none"/><path d="{"".join(v)}" stroke="{V}" stroke-width="{lw}" fill="none"/><path d="{"".join(ub)}" fill="{U}"/><path d="{"".join(vb)}" fill="{V}"/></g>'); return s
    def volume(s,a=0,b=None,hot=()):
        d=s.d.iloc[a:b]; m=s.d['v'].max(); w=max(s.bw*.68,1.2); c='#4A4F5B' if s.night else '#B9B7AC'; P=[];Q=[]
        for k,v in enumerate(d['v']):
            h=v/m*s.vh; (Q if a+k in hot else P).append(f'M{f1(s.x(a+k)-w/2)} {f1(s.base)}v-{f1(h)}h{f1(w)}v{f1(h)}z')
        s.a.append(f'<path d="{"".join(P)}" fill="{c}"/>'); 
        if Q: s.a.append(f'<path d="{"".join(Q)}" fill="{"#FFE14D" if s.night else "#16181D"}"/>')
        return s
    def line(s,y,color,w=4,dash='',a=0,b=None):
        y=np.asarray(y,float)[a:b]; o=[]; pen=False
        for k,v in enumerate(y):
            if np.isnan(v) or v<s.lo*.97 or v>s.hi*1.03: pen=False; continue
            o.append(('L' if pen else 'M')+f'{f1(s.x(a+k))} {f1(s.y(v))}'); pen=True
        s.a.append(f'<path d="{"".join(o)}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>'); return s
    def seg(s,p,color=INK,w=4,dash='',arrow=False):
        q=[(s.x(s.i(i) if isinstance(i,str) else i),s.y(v)) for i,v in p]; s.a.append(f'<path d="M'+'L'.join(f'{f1(a)} {f1(b)}' for a,b in q)+f'" fill="none" stroke="{color}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
        if arrow:
            (a,b),(c,e)=q[-2:]; t=np.arctan2(e-b,c-a); s.a.append(f'<path d="M{f1(c)} {f1(e)}L{f1(c-20*np.cos(t-.45))} {f1(e-20*np.sin(t-.45))}M{f1(c)} {f1(e)}L{f1(c-20*np.cos(t+.45))} {f1(e-20*np.sin(t+.45))}" stroke="{color}" stroke-width="{w}" stroke-linecap="round" fill="none"/>')
        return s
    def hline(s,p,color=INK,w=3,dash='10 8',a=None,b=None):
        x0=s.x0 if a is None else s.x(s.i(a) if isinstance(a,str) else a); x1=s.x1 if b is None else s.x(s.i(b) if isinstance(b,str) else b); y=s.y(p); s.a.append(f'<path d="M{f1(x0)} {f1(y)}H{f1(x1)}" stroke="{color}" stroke-width="{w}"'+(f' stroke-dasharray="{dash}"' if dash else '')+' fill="none"/>'); return s
    def band(s,p0,p1,color=MARK,op=.55,a=None,b=None,back=True):
        x0=s.x0 if a is None else s.x(s.i(a) if isinstance(a,str) else a); x1=s.x1 if b is None else s.x(s.i(b) if isinstance(b,str) else b); y0,y1=s.y(max(p0,p1)),s.y(min(p0,p1)); e=f'<rect x="{f1(x0)}" y="{f1(y0)}" width="{f1(x1-x0)}" height="{f1(y1-y0)}" fill="{color}" opacity="{op}"/>'; s.a.insert(0,e) if back else s.a.append(e); return s
    def shade(s,a,b,color='#EFEEE7',op=1):
        x0,x1=[s.x(s.i(z) if isinstance(z,str) else z) for z in(a,b)]; s.a.insert(0,f'<rect x="{f1(x0-s.bw/2)}" y="{s.top}" width="{f1(x1-x0+s.bw)}" height="{f1(s.base-s.top)}" fill="{color}" opacity="{op}"/>'); return s
    def ring(s,i,p,r=24,color=INK,w=4):
        i=s.i(i) if isinstance(i,str) else i; s.a.append(f'<circle cx="{f1(s.x(i))}" cy="{f1(s.y(p))}" r="{r}" fill="none" stroke="{color}" stroke-width="{w}"/>'); return s
    def dot(s,i,p,r=8,color=INK):
        i=s.i(i) if isinstance(i,str) else i; s.a.append(f'<circle cx="{f1(s.x(i))}" cy="{f1(s.y(p))}" r="{r}" fill="{color}"/>'); return s
    def lab(s,x,y,t,cls='',an='s',w=None):
        if an=='s': st=f'left:{f1(x)}px;top:{f1(y)}px'
        else:
            w=w or max(40,round(sum(24 if ord(c)>0x2000 else 13.4 for c in re.sub('<[^>]+>','',t))+26)); st=f'left:{f1(x-w/2 if an=="m" else x-w)}px;top:{f1(y)}px;width:{w}px;text-align:{"center" if an=="m" else "right"}'
        s.t.append(f'<p class="lab{" "+cls if cls else ""}" style="{st}">{t}</p>'); return s
    def at(s,i,p,t,cls='k',dx=0,dy=0,an='m',w=None):
        i=s.i(i) if isinstance(i,str) else i; return s.lab(s.x(i)+dx,s.y(p)+dy,t,cls,an,w)
    def num(s,i,p,n,dx=0,dy=0):
        i=s.i(i) if isinstance(i,str) else i; s.t.append(f'<p class="num" style="position:absolute;left:{f1(s.x(i)+dx-20)}px;top:{f1(s.y(p)+dy-20)}px">{n}</p>'); return s
    def html(s,aria,style=''):
        return f'<div class="fig" style="width:{s.w}px;height:{s.h}px;flex:none;{style}"><svg aria-label="{html.escape(aria,quote=True)}" style="position:absolute;left:0;top:0" width="{s.w}" height="{s.h}" viewBox="0 0 {s.w} {s.h}">{"".join(s.a)}</svg>{"".join(s.t)}</div>'
ORDER='cover gist order parts candle frames logscale adjust closes shapes hammer candletest volume climax profile trend stages ma lag levels leveltest trendline breakout gaps families dbottom hs shapetest quiz quizans indic rsi macdbb vol atr market context checklist q1 a1 q2 a2 q3 a3 all papers mistakes plan method sources'.split()
PG={k:i+1 for i,k in enumerate(ORDER)}
PARTS={0:'시작하기 전에',1:'1부 화면 읽기',2:'2부 캔들과 거래량',3:'3부 추세와 자리',4:'4부 차트 모양',5:'5부 보조지표',6:'6부 순서대로 읽기',7:'7부 얼마나 믿을까'}
SRC='자료: 한국거래소 시세(FinanceData)'; CALC='2015~2026년 코스피·코스닥 전 종목, 작성자 계산'
DECK=R+'../슬라이드_원본/'; OUT=DECK+'slides/'
def slide(id,part,title,body,src='',notes='',night=False,lead='',tr='fade'):
    assert notes.strip(),id
    n=re.sub(r'\s+',' ',notes).strip(); assert '<' not in n,id
    s=f'<section id="{id}"{" class=" + chr(34)+"night"+chr(34) if night else ""} lang="ko" data-transition="{tr}">\n<p class="eye">{part}</p>\n<h2>{title}</h2>\n'+(f'<p class="lead">{lead}</p>\n' if lead else '')+body.strip()+(f'\n<p class="src">{src}</p>' if src else '')+f'\n<div class="pg"></div>\n<aside>{n}</aside>\n</section>\n'
    open(OUT+id+'.html','w',encoding='utf-8').write(s); return len(s)
def items(L,gap=26,w=''):
    return f'<div class="stack" style="gap:{gap}px;{w}">'+''.join(f'<div class="item"><p class="num">{n}</p><div><h3>{a}</h3><p class="t">{b}</p></div></div>' for n,a,b in L)+'</div>'
