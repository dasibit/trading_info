(()=>{const D=window.D;
const $=i=>document.getElementById(i), won=n=>n.toLocaleString('ko-KR'), S=D.S, a=k=>`<a href="${S[k][1]}">${S[k][0]}</a>`;
const sg=(v,k=1)=>(v<0?'−':'+')+won(Math.abs(+v.toFixed(k)));
const bars=(rows,max,u)=>rows.map(r=>`<div class="row${r[3]?' on':''}"><span>${r[0]}${r[1]?`<small>${r[1]}</small>`:''}</span><div class="trk"><i style="--p:${(Math.max(r[2],0)/max).toFixed(3)}"></i><b>${r[4]||won(r[2])+u}</b></div></div>`).join('');

/* price chart */
const P=(s,k)=>{const t=s.split(' ').map(u=>u.split(':')),q=k.split(' ').map(Number),b=t[0][1]/q[0];return t.map((u,i)=>({d:u[0],v:+u[1],k:Math.round(q[i]*b)}))}, dd=P(D.day,D.kday), ww=P(D.wk,D.kwk), fd=d=>`20${d.slice(0,2)}.${+d.slice(2,4)}.${+d.slice(4)}`;
const EV=D.EV, ax=v=>v>=1e4?(v/1e4).toLocaleString('ko-KR')+'만':won(v), svg=$('pc'), tip=$('tip'); let rng='1y', geo=null, cur=-1;
const drawP=()=>{const W=svg.clientWidth; if(!W)return; const H=W<520?320:Math.max(360,Math.min(470,W*.7)), one=rng==='1y', A=one?dd:ww, [lo,hi,gs]=one?D.y1:D.y5, L=46,R=12,T=one?40:22,B=30, n=A.length;
 const x=i=>L+i/(n-1)*(W-L-R), y=v=>T+(hi-v)/(hi-lo)*(H-T-B); geo={A,x,y,L,R,W,n};
 svg.setAttribute('viewBox',`0 0 ${W} ${H}`); svg.setAttribute('height',H);
 let s=''; for(let v=lo;v<=hi;v+=gs)s+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-8}" y="${y(v)+4}" text-anchor="end" font-size="13" fill="var(--mut)">${ax(v)}</text>`;
 const step=n<100?1:W<520?3:2; let prev=''; const sh=one&&n<45, ev=Math.max(1,Math.ceil(n/(W<520?4:7))); if(sh)A.forEach((p,i)=>{if((n-1-i)%ev===0)s+=`<text x="${Math.min(W-R-14,Math.max(L+14,x(i)))}" y="${H-8}" text-anchor="middle" font-size="13" fill="var(--mut)">${+p.d.slice(2,4)}.${+p.d.slice(4)}</text>`});
 A.forEach((p,i)=>{const k=one?p.d.slice(0,4):p.d.slice(0,2); if(k!==prev){const m=+p.d.slice(2,4), show=one?(i>(n<100?0:8)&&(m-1)%step===0):i>3; if(show&&!sh)s+=`<text x="${Math.max(L+14,x(i))}" y="${H-8}" text-anchor="middle" font-size="13" fill="var(--mut)">${one?m+'월':'20'+k}</text>`; prev=k}});
 const path=f=>A.map((p,i)=>(i?'L':'M')+x(i).toFixed(1)+','+y(p[f]).toFixed(1)).join(''), pv=path('v');
 s+=`<path d="${pv}L${x(n-1)},${y(lo)}L${x(0)},${y(lo)}Z" fill="var(--field)" opacity=".75"/><path d="${path('k')}" fill="none" stroke="var(--acc)" stroke-width="2" stroke-dasharray="6 4" stroke-linejoin="round"/><path d="${pv}" fill="none" stroke="var(--ink)" stroke-width="2" stroke-linejoin="round"/>`;
 if(one)EV.forEach((e,j)=>{const i=A.findIndex(p=>p.d===e[0]), cy=y(A[i].v)+(e[3]?(e[3]!==1?e[3]:28):-26), cx=x(i)+(e[4]||0); s+=`<path d="M${x(i)},${y(A[i].v)}L${cx},${cy}" stroke="var(--ink)"/><circle cx="${cx}" cy="${cy}" r="11" fill="var(--ink)" stroke="var(--bg)" stroke-width="2"/><text x="${cx}" y="${cy+4.5}" text-anchor="middle" font-size="13" font-weight="700" fill="var(--bg)">${j+1}</text>`});
 else D.pk.forEach(q=>{const i=A.reduce((m,p,k)=>q[0]>0?(p.v>A[m].v?k:m):(p.v<A[m].v?k:m),0), e=x(i)>W*.6; s+=`<circle cx="${x(i)}" cy="${y(A[i].v)}" r="4" fill="var(--ink)"/><text x="${x(i)+(e?-10:10)}" y="${y(A[i].v)+(q[0]>0?-6:18)}" text-anchor="${e?'end':'start'}" font-size="13" font-weight="600" fill="var(--ink)">${q[1]}</text>`});
 s+=`<circle cx="${x(n-1)}" cy="${y(A[n-1].v)}" r="5" fill="var(--ink)" stroke="var(--bg)" stroke-width="2"/><g id="cr" opacity="0"><line y1="${T}" y2="${H-B}" stroke="var(--ink)"/><circle r="5" fill="var(--ink)" stroke="var(--bg)" stroke-width="2"/><circle r="4" fill="var(--acc)" stroke="var(--bg)" stroke-width="2"/></g>`;
 svg.innerHTML=s;tip.style.opacity=0;cur=-1};
const show=i=>{const g=geo; i=Math.max(0,Math.min(g.n-1,i)); cur=i; const p=g.A[i], c=$('cr'), q=c.children, X=g.x(i); c.setAttribute('opacity',1); q[0].setAttribute('x1',X); q[0].setAttribute('x2',X); q[1].setAttribute('cx',X); q[1].setAttribute('cy',g.y(p.v)); q[2].setAttribute('cx',X); q[2].setAttribute('cy',g.y(p.k)); tip.innerHTML=`<b>${won(p.v)}원</b>${fd(p.d)}<br>${D.idx}만큼이면 ${won(p.k)}원`; tip.style.opacity=1; const w=tip.offsetWidth; tip.style.left=Math.max(0,Math.min(g.W-w,X>g.W/2?X-w-12:X+12))+'px'; tip.style.top='0px'};
const hide=()=>{$('cr')?.setAttribute('opacity',0);tip.style.opacity=0};
svg.addEventListener('pointermove',e=>{const r=svg.getBoundingClientRect(); show(Math.round((e.clientX-r.left-geo.L)/(geo.W-geo.L-geo.R)*(geo.n-1)))}); svg.addEventListener('pointerleave',hide); svg.addEventListener('blur',hide);
svg.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();show((cur<0?geo.n-1:cur)+(e.key==='ArrowLeft'?-1:1))}});
const setR=r=>{rng=r;const one=r==='1y';$('r1').setAttribute('aria-pressed',one);$('r5').setAttribute('aria-pressed',!one);$('pt').textContent=one?D.pt:'2022년부터 주간 종가';$('kl').textContent=won((one?dd:ww).at(-1).k)+'원';$('nt').hidden=!one;drawP()};
$('r1').onclick=()=>setR('1y');$('r5').onclick=()=>setR('5y');if(!D.y5)$('r1').parentNode.hidden=true; const roP=new ResizeObserver(drawP); roP.observe(svg);

/* drivers */
const DR=D.DR, nm={up:'▲ 상방',dn:'▼ 하방',bo:'↕ 양방향'}, pw=['','작음','중간','큼']; let fa='전체', fb='전체', all=false;
const drawD=()=>{const free=fa==='전체'&&fb==='전체', top=free&&!all, r=DR.filter(d=>(fa==='전체'||d[0]===fa)&&(fb==='전체'||d[1]===fb)&&(!top||d[3]===3)).sort((p,q)=>q[3]-p[3]);
 $('cnt').textContent=top?`영향이 큰 ${r.length}개를 먼저 보여 줍니다.`:`${r.length}개를 영향이 큰 순서로 보여 줍니다.`;
 $('dl').innerHTML=r.map(d=>`<li><span><span class="chip ${d[0]}">${nm[d[0]]}</span></span><div><h3>${d[4]}</h3><time>${d[2]}</time></div><p>${d[5]}<span>${d[6].map(a).join('')}</span></p><div class="m"><span class="dots" role="img" aria-label="영향 ${pw[d[3]]}">${'●'.repeat(d[3])}${'○'.repeat(3-d[3])}</span>${d[1]}</div></li>`).join('')||'<li>해당하는 재료가 없습니다.</li>';
 $('more').hidden=!free;$('more').textContent=all?'영향이 큰 재료만 보기':`${DR.length}개 모두 보기`};
const btns=(id,arr,set)=>{$(id).innerHTML=arr.map((v,i)=>`<button data-v="${v[0]}" aria-pressed="${!i}">${v[1]}</button>`).join('');$(id).onclick=e=>{const b=e.target.closest('button');if(!b)return;set(b.dataset.v);[...$(id).children].forEach(c=>c.setAttribute('aria-pressed',c===b));drawD()}};
btns('f1',[['전체','전체 방향'],['up',nm.up],['dn',nm.dn],['bo',nm.bo]],v=>fa=v);btns('f2',[['전체','전체 분야'],...[...new Set(DR.map(d=>d[1]))].map(v=>[v,v])],v=>fb=v);
$('more').onclick=()=>{all=!all;drawD();if(!all)$('drivers').scrollIntoView()};drawD();

/* days left */
const now=new Date(), t0=new Date(now.getFullYear(),now.getMonth(),now.getDate());
document.querySelectorAll('#tl time[data-d]').forEach(t=>{const [Y,M,Z]=t.dataset.d.split('-'),n=Math.round((new Date(+Y,M-1,+Z)-t0)/864e5);t.nextElementSibling.textContent=n>0?`D-${n}`:n===0?'오늘':'지남'});

/* quarterly bars: sales on top, operating profit below */
const ro=[], watch=(el,f)=>{const o=new ResizeObserver(f);o.observe(el);ro.push(o)};
const Q=D.Q, qs=$('qc');
const drawQ=()=>{const W=qs.clientWidth;if(!W)return;const n=Q.length,w=W/n,bw=Math.min(30,w*.5),fs=w<46?12:13,f1=v=>w<58&&Math.abs(v)>=9999.5?(v/1e4).toFixed(Math.abs(v)>=1e6?0:1)+'조':(v<0?'−':'')+won(Math.abs(Math.round(v)));
 const blk=(k,top,h,col)=>{const v=Q.map(q=>q[k]),mx=Math.max(0,...v),mn=Math.min(0,...v),s=h/((mx-mn)||1),y0=top+20+mx*s;return{end:y0-mn*s+(mn<0?20:0),svg:`<line x1="0" x2="${W}" y1="${y0}" y2="${y0}" stroke="var(--mut)"/>`+v.map((q,i)=>{const c=w*i+w/2,z=Math.abs(q)*s,g=q<0?-1:1,r=Math.min(4,z/2),b=z<1.5?`<rect x="${c-bw/2}" y="${y0-.75}" width="${bw}" height="1.5" fill="${col(i)}"/>`:`<path d="M${c-bw/2},${y0}V${y0-g*(z-r)}q0,${-g*r} ${r},${-g*r}h${bw-2*r}q${r},0 ${r},${g*r}V${y0}Z" fill="${col(i)}"/>`;return b+`<text x="${c}" y="${q<0?y0+z+16:y0-z-7}" text-anchor="middle" font-size="${fs}" font-weight="${i===n-1?700:500}" fill="var(--ink)">${f1(q)}</text>`}).join('')}};
 const A=blk(1,0,122,i=>i===n-1?'var(--acc)':'color-mix(in srgb,var(--acc) 45%,var(--bg))'),B=blk(2,A.end+30,92,()=>'var(--ink)'),H=B.end+4;qs.setAttribute('viewBox',`0 0 ${W} ${H}`);qs.setAttribute('height',H);
 qs.innerHTML=A.svg+B.svg+Q.map((q,i)=>`<text x="${w*i+w/2}" y="${A.end+20}" text-anchor="middle" font-size="${fs}" fill="var(--mut)">${W<470?q[0].replace('년 ','.'):q[0]}</text><rect x="${w*i}" y="0" width="${w}" height="${H}" fill="transparent"><title>${q[0]} 매출 ${won(q[1])}억원, 영업이익 ${won(q[2])}억원</title></rect>`).join('')};
watch(qs,drawQ);

/* line charts with direct labels: cfg {id,x:[],s:[[name,color,[values],[label idx,dy]...]],y:[lo,hi,step],u} */
const drawL=c=>{const el=$(c.id),W=el.clientWidth;if(!W)return;const H=c.h||300,L=6,R=c.r||44,T=26,B=30,n=c.x.length,[lo,hi,st]=c.y,x=i=>L+16+i/(n-1)*(W-L-R-16),y=v=>T+(hi-v)/(hi-lo)*(H-T-B);el.setAttribute('viewBox',`0 0 ${W} ${H}`);el.setAttribute('height',H);let s='';
 for(let v=lo;v<=hi+1e-9;v+=st)s+=`<line x1="${L}" x2="${W-R+18}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${W}" y="${y(v)+4}" text-anchor="end" font-size="13" fill="var(--mut)">${won(+v.toFixed(2))}</text>`;
 const every=Math.ceil(n*46/(W-L-R));c.x.forEach((t,i)=>{if((n-1-i)%every===0)s+=`<text x="${x(i)}" y="${H-8}" text-anchor="middle" font-size="13" fill="var(--mut)">${t}</text>`});
 c.s.forEach(q=>{s+=`<path d="${q[2].map((v,i)=>v==null?'':((i&&q[2][i-1]!=null)?'L':'M')+x(i).toFixed(1)+','+y(v).toFixed(1)).join('')}" fill="none" stroke="${q[1]}" stroke-width="2.5" stroke-linejoin="round"${q[4]?` stroke-dasharray="${q[4]}"`:''}/>`});
 s+=c.x.map((t,i)=>`<g><title>${t} ${c.s.map(q=>q[2][i]==null?'':`${q[0]} ${won(q[2][i])}${c.u}`).filter(Boolean).join(', ')}</title><rect x="${x(i)-(W-L-R)/n/2}" y="${T}" width="${(W-L-R)/n}" height="${H-T-B}" fill="transparent"/>${c.s.map(q=>q[2][i]==null?'':`<circle cx="${x(i)}" cy="${y(q[2][i])}" r="4" fill="${q[1]}" stroke="var(--bg)" stroke-width="1.5"/>`).join('')}</g>`).join('');
 c.s.forEach(q=>q[3].forEach(l=>s+=`<text x="${x(l[0])}" y="${y(q[2][l[0]])+l[1]}" text-anchor="${l[0]===n-1&&!l[2]?'middle':l[2]||'middle'}" font-size="13" font-weight="600" fill="var(--ink)">${won(q[2][l[0]])}${c.lu||''}</text>`));el.innerHTML=s};
(D.LC||[]).forEach(c=>watch($(c.id),()=>drawL(c)));

/* people map. node: k:[name,role,col,row,class,desc,group]. edge: [a,b,type,label,spec,text,src,bundle] */
const N=D.N,E=D.E,GR=D.GR,Yr=D.Yr||[34,174,314,454,594]; let C=[0,0,0,0,0,0];
const X=k=>C[N[k][2]],Y=k=>Yr[N[k][3]],To=k=>Y(k)-29,Bo=k=>Y(k)+29,Le=k=>X(k)-69,Ri=k=>X(k)+69,Gp=i=>(C[i]+C[i+1])/2;
/* H: side to side. V: straight up/down (dx). Z: leave a (dx) to lane r,o then to b (dx). U: side of a to column gap g,o then to side of b */
const geoE=e=>{const [k,b,,,q]=e,t=q[0];
 if(t==='H'){const l=X(k)<X(b),y=Y(k)+(q[1]||0);return[`M${l?Ri(k):Le(k)},${y}H${l?Le(b):Ri(b)}`,q[2]!=null?Gp(q[2]):(X(k)+X(b))/2,y]}
 if(t==='V'){const d=Y(k)<Y(b),x=X(k)+(q[1]||0),y1=d?Bo(k):To(k),y2=d?To(b):Bo(b);return[`M${x},${y1}V${y2}`,x,y1+(y2-y1)*(q[2]??.5)]}
 if(t==='Z'){const [,r,o,da=0,db=0,lx]=q,d=Y(k)<Y(b),ya=Yr[r]+29+o,x1=X(k)+da,x2=X(b)+db,y1=ya>Y(k)?Bo(k):To(k),y2=ya>Y(b)?Bo(b):To(b);return[`M${x1},${y1}V${ya}H${x2}V${y2}`,lx!=null?(lx%1?Gp(Math.floor(lx)):C[lx]):(x1+x2)/2,ya]}
 if(t==='U'){const [,g,o,da=0,db=0,ly=.5]=q,gx=Gp(g)+o,ya=Y(k)+da,yb=Y(b)+db;return[`M${gx>X(k)?Ri(k):Le(k)},${ya}H${gx}V${yb}H${gx>X(b)?Ri(b):Le(b)}`,gx,ya+(yb-ya)*ly]}};
const TY={fam:'가족',eq:'지분',ln:D.TYln||'거래·계약',ed:'직책·학교'}, mapEl=$('map'), ms=$('ms'); let sel='', mt='전체';
mapEl.innerHTML=`<svg aria-hidden="true">${E.map((e,i)=>e[4]?`<path class="${e[2]}" data-i="${i}"/>`:'').join('')}</svg>`+E.map((e,i)=>e[3]&&e[4]?`<em data-i="${i}">${e[3]}</em>`:'').join('')+GR.map((g,i)=>`<span class="gh" style="order:${i*10}">${g}</span>`).join('')+Object.entries(N).map(([k,n])=>`<button data-k="${k}" class="${n[4]}" style="order:${n[6]*10+1}">${n[0]}<small>${n[1]}</small></button>`).join('');
const layM=()=>{const cw=ms.clientWidth-8, list=cw<1000;mapEl.classList.toggle('list',list);if(list){mapEl.style.cssText='';return}
 const W=Math.max(1060,Math.min(cw,1232)),H=D.mapH||628;mapEl.style.width=W+'px';mapEl.style.height=H+'px';C=C.map((_,i)=>83+i*(W-166)/5);
 const sv=mapEl.firstChild;sv.setAttribute('viewBox',`0 0 ${W} ${H}`);sv.setAttribute('width',W);sv.setAttribute('height',H);
 mapEl.querySelectorAll('path').forEach(p=>p.setAttribute('d',geoE(E[p.dataset.i])[0]));mapEl.querySelectorAll('em').forEach(m=>{const q=geoE(E[m.dataset.i]);m.style.left=q[1]+'px';m.style.top=q[2]+'px'});mapEl.querySelectorAll('button').forEach(b=>{b.style.left=Le(b.dataset.k)+'px';b.style.top=To(b.dataset.k)+'px'})};
const act=e=>(mt==='전체'||e[2]===mt)&&(!sel||e[0]===sel||e[1]===sel), who=k=>N[k][0];
const drawM=()=>{const idle=!sel&&mt==='전체', on=new Set(sel?[sel]:[]), lit=new Set();E.forEach((e,i)=>{if(act(e)){on.add(e[0]);on.add(e[1]);lit.add(i)}});
 const lab=i=>lit.has(i)||(E[i][7]&&[...lit].some(j=>E[j][7]===E[i][7]));
 mapEl.querySelectorAll('path').forEach(p=>{const l=lit.has(+p.dataset.i);p.classList.toggle('hi',l&&!idle);p.classList.toggle('off',!l)});if(!idle)mapEl.querySelectorAll('path.hi').forEach(p=>p.parentNode.append(p));
 mapEl.querySelectorAll('em').forEach(p=>p.classList.toggle('off',!lab(+p.dataset.i)));
 mapEl.querySelectorAll('button').forEach(q=>{q.classList.toggle('off',!on.has(q.dataset.k));q.classList.toggle('sel',q.dataset.k===sel);q.setAttribute('aria-pressed',q.dataset.k===sel)});
 const ls=E.filter(act), src=e=>e[6]?a(e[6]):'';
 $('mp').innerHTML=idle?D.idle:sel?`<div><h3>${who(sel)}</h3><p style="margin:0">${N[sel][5]}</p></div><ul>${ls.map(e=>{const o=e[0]===sel?e[1]:e[0];return`<li><span class="chip bo">${TY[e[2]]}</span><b>${who(o)}</b> ${e[5]}${src(e)}</li>`}).join('')||'<li>고른 종류에 해당하는 연결이 없습니다.</li>'}</ul>`
 :`<div><h3>${TY[mt]}</h3><p style="margin:0">연결 ${ls.length}개입니다.</p></div><ul>${ls.map(e=>`<li><b>${who(e[0])} · ${who(e[1])}</b> ${e[5]}${src(e)}</li>`).join('')}</ul>`};
mapEl.onclick=e=>{const q=e.target.closest('button');if(q){sel=sel===q.dataset.k?'':q.dataset.k;drawM()}};
$('mf').innerHTML=[['전체','전체'],...Object.entries(TY).filter(t=>E.some(e=>e[2]===t[0]))].map((v,i)=>`<button data-v="${v[0]}" aria-pressed="${!i}">${i?`<svg width="26" height="8" aria-hidden="true"><path class="${v[0]}" d="M2,4H24" fill="none" stroke-width="2"/></svg>`:''}${v[1]}</button>`).join('');$('mf').onclick=e=>{const q=e.target.closest('button');if(!q)return;mt=q.dataset.v;sel='';[...$('mf').children].forEach(c=>c.setAttribute('aria-pressed',c===q));drawM()};
layM();drawM();watch(ms,layM);

/* price from profit(or sales) x multiple */
const CA=D.CA;if(CA){const c1=$('c1'),c2=$('c2'),q=$('cq'),PS=CA.ps,J=v=>Math.abs(v)>=1e4?(v/1e4).toLocaleString('ko-KR',{maximumFractionDigits:1})+'조원':won(Math.round(v))+'억원',rd=v=>{const p=v>=1e6?1e4:v>=1e5?1e3:v>=1e4?100:10;return Math.round(v/p)*p};
 q.innerHTML=PS.map((p,i)=>`<button type="button" data-i="${i}">${p[0]}</button>`).join('');
 const calc=()=>{const v=+c1.value,m=+c2.value,cap=v*m,pr=cap*1e8/CA.sh,r=pr/CA.px-1,pc=Math.round(Math.abs(r)*100);$('o1').textContent=J(v);$('o2').textContent=won(m)+'배';
 $('cc').innerHTML=`<div><h4>계산한 주가</h4>${bars([['계산한 주가','',pr,1,'약 '+won(rd(pr))+'원'],['현재가','',CA.px,0,won(CA.px)+'원'],[CA.hl,'',CA.hi,0,won(CA.hi)+'원']],Math.max(pr,CA.px,CA.hi),'')}</div><div><h4>회사 전체의 값</h4>${bars([['계산한 값','',cap,1,J(cap)],['지금 시가총액',CA.cn||'',CA.px*CA.sh/1e8,0,J(CA.px*CA.sh/1e8)]],Math.max(cap,CA.px*CA.sh/1e8),'')}</div>`;
 $('cs').innerHTML=r<-.05?`<b>이 가정이면 지금 주가가 ${pc}% 비싼 쪽입니다.</b> 이익이 더 늘거나 더 높은 배수를 받아야 지금 값이 설명됩니다.`.replace(pc+'% 비싼',Math.round((CA.px/pr-1)*100)+'% 비싼'):r<=.05?'<b>지금 주가와 비슷한 가정입니다.</b> 시장이 이 정도는 이미 값에 담았다고 볼 수 있습니다.':r<=.4?`<b>현재가보다 ${pc}% 높은 값이 나옵니다.</b> ${CA.w}와 배수가 함께 이뤄져야 하는 숫자입니다.`:`<b>현재가보다 ${pc}% 높은 값입니다.</b> ${CA.w}와 배수 가운데 하나만 어긋나도 차이가 크게 줄어듭니다.`;
 [...q.children].forEach((b,i)=>b.setAttribute('aria-pressed',PS[i][1]===v&&PS[i][2]===m))};
 [c1,c2].forEach(e=>e.addEventListener('input',calc));q.onclick=e=>{const b=e.target.closest('button');if(b)[c1,c2].forEach((c,i)=>{c.value=PS[b.dataset.i][i+1];c.dispatchEvent(new Event('input',{bubbles:true}))})};calc()}
})();