"""투자가능점수 계산표(xlsx)의 숫자로 점수 설명을 만들어 레포트 HTML에 붙인다.

쓰는 법:  python3 점수_설명_붙이기.py [HTML ...]
          HTML을 적지 않으면 같은 폴더의 레포트와 ../web/37-page.html을 고친다.
필요한 것: Python 3.10 이상, openpyxl
여러 번 돌려도 같은 결과가 나온다. 예전에 붙인 설명은 지우고 새로 붙인다.
"""
import html, math, os, re, sys
from pathlib import Path
import openpyxl

HERE = Path(__file__).resolve().parent
BOOK = HERE / '투자가능점수_계산표.xlsx'
MARK = ('<!-- 설명 시작 -->', '<!-- 설명 끝 -->')

# ── 1. 계산표 읽기와 점수 계산 ───────────────────────────────────────────
if not BOOK.exists():
    sys.exit(f'계산표가 없습니다: {BOOK}')
W = openpyxl.load_workbook(BOOK, data_only=True)

def table(name):
    ws = W[name]
    head = [str(c.value or '').replace('\n', '') for c in ws[4]]
    return [dict(zip(head, [c.value for c in row])) for row in ws.iter_rows(min_row=5, max_row=104) if row[0].value]

RAW, BIZ = table('원자료'), table('사업평가')
_bp = W['배점표']
RULE = {r: (_bp.cell(r, 3).value, _bp.cell(r, 4).value, _bp.cell(r, 5).value) for r in [*range(6, 20), *range(23, 36)]}
TURN, LESS, OCFPOS, NEUTRAL, CUT, PENALTY, GA, GB, GC, GD = (_bp.cell(r, 3).value for r in range(46, 56))
ROW = dict(roe=6, opm=7, sg=8, sc=9, og=10, de=11, cu=12, ic=13, oc=14, fc=15, fp=16, per=17, pbr=18, dy=19)
FROW = dict(roe=23, nig=24, nic=25, ry=32, rr=33, per=34, pbr=35)
KIND = {'은행': (26, 29), '보험': (27, 30), '증권': (28, 31)}
CAT = dict(roe='수익성', opm='수익성', sg='성장성', sc='성장성', og='성장성', nig='성장성', nic='성장성', de='안정성', cu='안정성', ic='안정성', cap='안정성', qual='안정성',
           oc='현금흐름', fc='현금흐름', fp='현금흐름', ry='현금흐름', rr='현금흐름', per='가치평가', pbr='가치평가', dy='가치평가')
CATS = ['수익성', '성장성', '안정성', '현금흐름', '가치평가', '사업']
FULL = dict(zip(CATS, (15, 15, 13, 12, 15, 30)))
num = lambda v: 0.0 if v is None else float(v)
clip = lambda v: max(0.0, min(1.0, v))
r1 = lambda v: math.floor(v * 10 + .5 + 1e-9) / 10   # 엑셀과 같은 반올림(소수 첫째 자리)

def line(v, zero, full, points):
    return 0.0 if v is None else points * clip((v - zero) / (full - zero))

def score(r, b, avg):
    """한 종목의 항목별 (값, 점수, 배점, 0점 기준, 만점 기준). avg=True면 이익과 현금흐름을 2023~2025년 평균으로 바꾼다."""
    ttm = lambda k: num(r[k + ' 2025년']) + num(r[k + ' 2026년 1~9월']) - num(r[k + ' 2025년 1~9월'])
    mean = lambda k: sum(num(r[f'{k} {y}년']) for y in (2023, 2024, 2025)) / 3
    pick = mean if avg else ttm
    cap, eq = r['시총(우선주 포함)'], r['지배주주자본 2026.9']
    ni = pick('지배주주순이익') - (0 if avg else num(r['PER·ROE에서 뺀 중단영업손익']))
    op, item = pick('영업이익'), {}
    roe, per, pbr = ni / ((eq + r['지배주주자본 2025.12']) / 2), (cap / ni if ni > 0 else None), cap / eq
    if r['유형'] != '일반':
        before, now = r['지배주주순이익 2025년 1~9월'], r['지배주주순이익 2026년 1~9월']
        a, z, ratio = r['지배주주순이익 2023년'], r['지배주주순이익 2025년'], r['규제자본비율 2026.9']
        qual = {'은행': r['고정이하여신비율 2026.9'], '보험': ratio - num(r['규제자본비율 2025.12']), '증권': ratio / (r['규제자본비율 2025.12'] or ratio) - 1}[r['유형']]
        back = num(r['2025년 배당금 지급']) + num(r['2025년 자사주 매입'])
        vals = dict(roe=roe, nig=((ni * .75 if avg else now) / before - 1) if before > 0 else None, nic=(z / a) ** .5 - 1 if a > 0 and z > 0 else None,
                    cap=ratio, qual=qual, ry=back / cap, rr=back / z, per=per, pbr=pbr)
        for k, v in vals.items():
            row = KIND[r['유형']][0 if k == 'cap' else 1] if k in ('cap', 'qual') else FROW[k]
            points = RULE[26 if k == 'cap' else 29 if k == 'qual' else row][0]
            item[k] = (v, line(v, RULE[row][1], RULE[row][2], points), points, RULE[row][1], RULE[row][2])
    else:
        sales, before = pick('매출'), r['매출 2025년 1~9월']
        grow = sales * .75 / before - 1 if avg else r['매출 2026년 1~9월'] / (before + num(r['전년 1~9월에 더한 합병 매출'])) - 1
        a, z = num(r['매출 2023년']), num(r['매출 2025년'])
        o0, o1 = num(r['영업이익 2025년 1~9월']), op * .75 if avg else num(r['영업이익 2026년 1~9월'])
        paid = [r[k] for k in ('이자 지급 2025년', '이자 지급 2025년 1~9월', '이자 지급 2026년 1~9월')]
        interest = None if None in paid else paid[0] + paid[2] - paid[1]
        cash = pick('영업현금흐름'); free = cash - pick('유·무형자산 취득')
        count = sum(num(r[f'영업현금흐름 {y}년']) > num(r[f'유·무형자산 취득 {y}년']) for y in (2023, 2024, 2025)) + (ttm('영업현금흐름') > ttm('유·무형자산 취득'))
        vals = dict(roe=roe, opm=op / sales if sales else None, sg=grow, sc=(z / a) ** .5 - 1 if a > 0 and z > 0 else None, og=None, de=r['부채총계 2026.9'] / r['자본총계 2026.9'],
                    cu=r['유동자산 2026.9'] / r['유동부채 2026.9'], ic=op / interest if interest and interest > 0 else None, oc=cash / op if op > 0 else None,
                    fc=free / sales if sales else None, fp=count, per=per, pbr=pbr, dy=num(r['2025년 주당배당금(원)']) / r['종가(원)'])
        for k, v in vals.items():
            points, zero, full = RULE[ROW[k]]; s = line(v, zero, full, points)
            if k == 'og':
                if o0 > 0 and o1 > 0: v = o1 / o0 - 1; s = line(v, zero, full, points)
                elif o0 > 0: v, s = '적자전환', 0.0
                elif o1 > 0: v, s = '흑자전환', points * TURN
                elif o1 > o0: v, s = '적자축소', points * LESS
                else: v, s = '적자확대', 0.0
            elif k == 'ic':
                if op <= 0: v, s = '영업적자', 0.0
                elif v is None: v, s = ('자료 없음' if None in paid else '이자 없음'), points
            elif k == 'oc' and op <= 0: v, s = ('영업적자, 현금은 흑자', points * OCFPOS) if cash > 0 else ('영업적자', 0.0)
            if r['중립 처리(1)'] == 1 and k in ('de', 'ic', 'oc', 'fc', 'fp'): s = points * NEUTRAL
            item[k] = (v, s, points, zero, full)
    fin, biz = sum(x[1] for x in item.values()), {k: num(b[c]) for k, c in (('pos', '시장지위(10)'), ('vis', '매출가시성(8)'), ('gro', '성장계획(6)'), ('rsk', '위험(6)'))}
    top = ttm('영업이익'); drop = PENALTY if not avg and top > 0 and num(r['2026년 3분기 영업이익']) * 4 < CUT * top else 0
    return dict(item=item, biz=biz, fin=fin, bs=sum(biz.values()), drop=drop, total=max(0.0, fin + sum(biz.values()) - drop), op=op, ni=ni)

S = []
for r, b in zip(RAW, BIZ):
    assert r['종목코드'] == b['종목코드']
    s = dict(code=str(r['종목코드']).zfill(6), name=r['종목명'], mkt=r['시장'], sec=r['업종'], typ=r['유형'], cap=r['시총 순위'], raw=r, now=score(r, b, False), avg=score(r, b, True))
    t = r1(s['now']['total']); s['t'], s['a'] = t, r1(s['avg']['total'])
    s['grade'] = r['등급 고정'] or ('A' if t >= GA else 'B' if t >= GB else 'C' if t >= GC else 'D' if t >= GD else 'E')
    S.append(s)
place = lambda s, group: 1 + sum(x['now']['total'] > s['now']['total'] + 1e-9 for x in group)   # 총점이 더 높은 종목 수 + 1
for s in S:
    s['peers'] = [x for x in S if x['sec'] == s['sec']]
    s['rank'], s['mrank'], s['srank'] = place(s, S), place(s, [x for x in S if x['mkt'] == s['mkt']]), place(s, s['peers'])
letter = lambda t: 'A' if r1(t) >= GA else 'B' if r1(t) >= GB else 'C' if r1(t) >= GC else 'D' if r1(t) >= GD else 'E'
bycat = lambda one: {c: (one['bs'] if c == '사업' else sum(x[1] for k, x in one['item'].items() if CAT[k] == c)) for c in CATS}

# ── 2. 숫자를 글로 바꾸기 ─────────────────────────────────────────────────
esc = lambda t: html.escape(t, quote=False)
def glue(t):   # 숫자 뒤의 조사와 단위가 다음 줄로 떨어지지 않게 묶는다
    return re.sub(r'(?<![\w>])([−+]?[\d,.]*\d(?:%p|%|배|점|곳|개|번|조원|억원)?)([가-힣]{1,3})(?=[\s.,)<]|$)', r'<span class="nw">\1\2</span>', t)
pct = lambda v, d=1: ('−' if round(v * 100, d) < 0 else '') + f'{abs(v) * 100:,.{d}f}%'
times = lambda v: f'{v:,.0f}배' if v >= 100 else f'{v:.1f}배'
growth = lambda v: v if isinstance(v, str) else f'{1 + v:.1f}배' if v >= 3 else ('+' if v > 0 else '') + pct(v)
won = lambda v: f'{abs(v) / 10000:,.1f}조원' if abs(v) >= 10000 else f'{abs(v):,.0f}억원'
pts = lambda v: f'{r1(v):.1f}'
signed = lambda v: ('+' if r1(abs(v)) > 0 and v > 0 else '−' if r1(abs(v)) > 0 else '') + f'{r1(abs(v)):.1f}'
NAME = dict(roe='ROE', opm='영업이익률', sg='매출 증가율', sc='매출 연평균 증가율', og='영업이익 증가율', de='부채비율', cu='유동비율', ic='이자보상배율', oc='영업현금흐름÷영업이익', fc='잉여현금흐름÷매출',
            fp='잉여현금흐름 흑자 횟수', per='PER', pbr='PBR', dy='배당수익률', nig='순이익 증가율', nic='순이익 연평균 증가율', ry='주주환원수익률', rr='주주환원율', pos='시장지위', vis='매출가시성', gro='성장계획', rsk='위험')
CAPNAME = {'은행': 'BIS 총자본비율', '보험': 'K-ICS 비율', '증권': '순자본비율'}
QUALNAME = {'은행': '고정이하여신비율', '보험': 'K-ICS 비율 변화', '증권': '순자본비율 변화'}
label = lambda s, k: CAPNAME[s['typ']] if k == 'cap' else QUALNAME[s['typ']] if k == 'qual' else NAME[k]
BMAX = dict(pos=10, vis=8, gro=6, rsk=6)
BAND = dict(pos=[(9, '9~10점', '세계 1위나 과점, 국내 독점'), (7, '7~8점', '세계 상위나 국내 1위'), (5, '5~6점', '국내 2~3위나 틈새 시장'), (3, '3~4점', '후발'), (0, '0~2점', '상업화 전')],
            vis=[(7, '7~8점', '수주잔고가 연매출의 2.5배 이상이거나 규제·구독형'), (5, '5~6점', '수주잔고가 연매출의 1~2.5배이거나 장기계약·필수소비'), (3, '3~4점', '단기 발주나 소비 경기에 따라 달라짐'), (1, '1~2점', '소수 고객이나 가격 사이클에 따라 달라짐'), (0, '0점', '매출이 거의 없음')],
            gro=[(5, '5~6점', '금액·시점·생산능력을 밝히고 실행 중'), (3, '3~4점', '금액이나 시점을 일부만 밝힘'), (1, '1~2점', '방향만 제시'), (0, '0점', '계획 없음')])

def band(k, v, more=False):
    """사업 점수가 어느 구간인지. more=True면 바로 위 구간의 조건도 적는다"""
    if k == 'rsk': return f'위 ‘위험’에 적은 내용으로 6점에서 {6 - v:.0f}점을 뺐다' if v < 6 else '뺀 점수가 없다'
    i = next(i for i, x in enumerate(BAND[k]) if v >= x[0]); up = BAND[k][i - 1]
    return f'{BAND[k][i][1]} 구간: {BAND[k][i][2]}' + (f'. {up[1]}은 {up[2]}' if more and i else '')

def show(s, k, v):
    """항목 값을 화면에 적는 모양"""
    if v is None: return '적자' if k == 'per' else '계산 불가'
    if isinstance(v, str): return v
    if k in ('de', 'cu'): return pct(v, 0)
    if k in ('sg', 'sc', 'og', 'nig', 'nic'): return growth(v)
    if k == 'pbr': return f'{v:.2f}배'
    if k == 'oc': return f'{v:.2f}배' if v >= 0 else f'−{-v:.2f}배'
    if k == 'per': return f'{v:,.1f}배'
    if k == 'ic': return times(v) if v >= 0 else f'−{times(-v)}'
    if k == 'fp': return f'{v}회'
    if k == 'cap': return pct(v, 1 if s['typ'] == '은행' else 0)
    if k == 'qual': return pct(v, 2) if s['typ'] == '은행' else ('+' if v > 0 else '') + pct(v) + ('p' if s['typ'] == '보험' else '')
    return pct(v)

def rule(s, k, v):
    if k in ('de', 'cu'): return pct(v, 0)
    if k in ('per', 'pbr', 'ic', 'oc'): return f'{v:g}배'
    if k == 'fp': return f'{v}회'
    if k == 'qual' and s['typ'] != '은행': return ('+' if v > 0 else '') + pct(v, 0) + ('p' if s['typ'] == '보험' else '')
    return pct(v, 1 if (k == 'cap' and s['typ'] == '은행') or k == 'qual' else 0)

def said(s, k, v):
    """문장 안에서 쓰는 값. 세 배가 넘는 증가는 '전년의 N배로 늘어'로 적는다"""
    return f'전년의 {1 + v:.1f}배로 늘어' if k in ('sg', 'og', 'nig') and not isinstance(v, str) and v >= 3 else show(s, k, v) + '로'

def gain(s, k, x):
    """점수를 받친 까닭"""
    v, got, full, zero, best = x; b = rule(s, k, best)
    if k == 'og' and v == '흑자전환': return '영업흑자로 돌아섰다'
    if k == 'ic' and v == '자료 없음': return '이자 지급액 자료가 없어 만점으로 처리했다'
    if k == 'ic' and v == '이자 없음': return '최근 4개 분기에 낸 이자가 사실상 없다'
    if k == 'ic': return f'영업이익이 이자의 {show(s, k, v)}다' + ('' if got >= full - 1e-9 else f'. 만점 기준은 {b}다')
    if k == 'oc' and isinstance(v, str): return '영업적자지만 영업현금흐름은 플러스다'
    if k == 'oc': return '영업이익보다 많은 현금이 들어왔다' if v >= 1 else f'영업이익의 {pct(v, 0)}가 현금으로 들어왔다'
    if k == 'fc': return f'설비투자를 하고도 매출의 {show(s, k, v)}가 현금으로 남았다'
    if k == 'fp': return f'네 기간 {"모두" if v == 4 else f"가운데 {v}번은"} 설비투자 뒤에도 현금이 남았다'
    if k == 'rr': return f'2025년 순이익의 {pct(v, 0)}를 주주에게 돌려줬다'
    if k == 'qual' and s['typ'] != '은행': return f"{QUALNAME[s['typ']][:-3]}이 2025년 말보다 {pct(abs(v))}{'p' if s['typ'] == '보험' else ''} {'올랐다' if v > 0 else '내렸다'}"
    if got >= full - 1e-9: return f'{said(s, k, v)} 만점 기준 {b}' + ('보다 낮다' if best < zero else '를 넘는다')
    return f'{said(s, k, v)} 배점의 {got / full * 100:.0f}%를 받았다'

def loss(s, k, x):
    """점수를 잃은 까닭"""
    v, got, full, zero, best = x; t, none = show(s, k, v), got <= 1e-9
    b = rule(s, k, best)
    lack = lambda: said(s, k, v) + (f' 0점 기준 {rule(s, k, zero)}' + ('를 넘는다' if best < zero else '에도 못 미친다') if none else f' 만점 기준 {b}' + ('보다 높다' if best < zero else '에 못 미친다'))
    if s['raw']['중립 처리(1)'] == 1 and k in ('de', 'ic', 'oc', 'fc', 'fp'): return '할부금융 자회사 때문에 값이 왜곡돼 배점의 절반만 줬다'
    if k == 'per' and v is None: return '순손실이라 PER을 계산할 수 없다'
    if k == 'roe' and v <= 0: return f'순손실이라 ROE가 {t}다'
    if k == 'opm' and v <= 0: return '영업적자라 남는 이익이 없다'
    if k in ('sg', 'nig') and v < 0: return f'1~9월 {"매출" if k == "sg" else "순이익"}이 {pct(-v)} 줄었다'
    if k == 'sc' and v is None: return '2023년 매출이 없어 증가율을 계산할 수 없다'
    if k in ('sc', 'nic') and v < 0: return f'2023년부터 2년 동안 {"매출" if k == "sc" else "순이익"}이 해마다 평균 {pct(-v)} 줄었다'
    if k == 'og': return {'적자전환': '영업적자로 돌아섰다', '적자확대': '영업적자가 더 커졌다', '적자축소': '영업적자가 줄어 배점의 3분의 1만 받았다', '흑자전환': '영업흑자로 돌아서 배점의 6분의 5를 받았다'}.get(v) or (f'1~9월 영업이익이 {pct(-v)} 줄었다' if v < 0 else lack())
    if k == 'cu' and none: return f'{t}. 1년 안에 갚을 돈이 1년 안에 현금이 될 자산보다 많다'
    if k == 'ic': return '영업적자라 이익으로 이자를 낼 수 없다' if v == '영업적자' else f'영업이익이 이자의 {t}다' + ('. 이익으로 이자를 다 내지 못한다' if v < 1 else f'. 만점 기준은 {b}다')
    if k == 'oc': return {'영업적자': '영업적자에 영업현금흐름도 마이너스다', '영업적자, 현금은 흑자': '영업적자지만 영업현금흐름이 플러스라 배점의 60%를 받았다'}.get(v) or ('영업이익은 났지만 영업현금흐름은 마이너스다' if v <= 0 else f'영업이익의 {pct(v, 0)}만 현금으로 들어왔다')
    if k == 'fc' and v < 0: return f'설비투자를 하고 나면 매출의 {pct(-v)}만큼 현금이 모자란다'
    if k == 'fc': return f'설비투자 뒤 남은 현금이 매출의 {t}다. 만점 기준은 {b}다'
    if k == 'fp': return '네 기간 모두 설비투자 뒤에 현금이 모자랐다' if v == 0 else f'네 기간 가운데 {4 - v}번은 설비투자 뒤에 현금이 모자랐다'
    if k == 'dy' and v == 0: return '2025년에 배당이 없었다'
    if k == 'ry': return f'배당과 자사주 매입이 시가총액의 {t}다. 만점 기준은 {b}다'
    if k == 'rr': return f'2025년 순이익의 {t}를 주주에게 돌려줬다. 만점 기준은 {b}다'
    if k == 'qual' and s['typ'] == '보험': return f'K-ICS 비율이 2025년 말보다 {pct(abs(v))}p {"올랐다" if v > 0 else "내렸다"}. 만점 기준은 {b}다'
    return lack()

def reasons(s, n=3):
    """점수를 가장 많이 받친 곳과 잃은 곳을 n개씩 고른다"""
    one, rows = s['now'], []
    for k, x in one['item'].items(): rows.append((k, x[1], x[2], x))
    for k, v in one['biz'].items(): rows.append((k, v, BMAX[k], None))
    up = sorted((r for r in rows if r[1] >= .75 * r[2] and not (r[0] == 'ic' and r[3][0] == '자료 없음')), key=lambda r: -r[1])[:n]
    if not up: up = sorted((r for r in rows if r[1] >= .4 * r[2]), key=lambda r: -r[1] / r[2])[:n]
    down = [r for r in sorted(rows, key=lambda r: r[1] - r[2]) if r[2] - r[1] >= .3 and r not in up][:n]
    tx = lambda r, f: band(r[0], r[1], f is loss) if r[3] is None else f(s, r[0], r[3])
    return ([(label(s, r[0]), '+' + pts(r[1]), tx(r, gain)) for r in up], [(label(s, r[0]), '−' + pts(r[2] - r[1]), tx(r, loss)) for r in down])

def shift(s):
    """이익을 3년 평균으로 바꿨을 때의 설명"""
    d = round(s['a'] - s['t'], 1); a, b = s['now'], s['avg']
    ch = [(b['item'][k][1] - x[1], k, x[0], b['item'][k][0]) for k, x in a['item'].items()]
    if a['drop']: ch.append((a['drop'], None, None, None))
    if abs(d) < 1: return f"이익과 현금흐름을 2023~2025년 평균으로 바꿔도 {s['a']:.1f}점으로 거의 같다."
    side = sorted((c for c in ch if c[0] * d > 0 and abs(c[0]) >= .5), key=lambda c: -abs(c[0]))[:3]
    part = ', '.join('급락 조정이 빠진다(+' + pts(c[0]) + '점)' if c[1] is None else f"{label(s, c[1])} {show(s, c[1], c[2])} → {show(s, c[1], c[3])}({signed(c[0])}점)" for c in side)
    return f"이익과 현금흐름을 2023~2025년 평균으로 바꾸면 {s['a']:.1f}점으로 {abs(d):.1f}점 {'높아진다' if d > 0 else '낮아진다'}." + (f' 가장 크게 바뀌는 곳은 {part}이다.' if part and not part.endswith('점)') else f' 크게 바뀌는 곳: {part}.' if part else '')

def checks(s):
    """먼저 확인할 것. 중요한 순서로 세 개까지"""
    a, x, L = s['now'], s['now']['item'], []; bank = s['typ'] != '일반'; d = round(s['a'] - s['t'], 1); safe = bycat(a)['안정성']
    if s['raw']['등급 고정']: L.append(f"회사가 영업을 계속할 수 있는지. 2025년 감사보고서에 계속기업 관련 중요한 불확실성이 적혀 있어 점수와 관계없이 {s['raw']['등급 고정']}등급으로 고정했다.")
    if a['drop']: q3 = num(s['raw']['2026년 3분기 영업이익']); L.append(f"3분기 영업이익이 {won(q3)}으로 줄어든 까닭과 4분기 실적." if q3 >= 0 else f"3분기에 영업손실 {won(q3)}이 난 까닭과 4분기 실적.")
    if s['t'] >= GB and d <= -15: L.append('지금 이익이 얼마나 이어질지. 이익이 평년 수준으로 돌아가면 점수가 크게 낮아진다.')
    if not bank and a['op'] <= 0: L.append('임상 결과와 기술이전 일정. 이익이 없어서 낮은 점수이고, 임상 성공 가능성은 이 점수에 들어 있지 않다.' if s['sec'] == '신약 개발' else '언제 영업흑자로 돌아설지. 적자가 이어지는 동안은 수익성과 가치평가 점수를 거의 받지 못한다.')
    if not bank and safe <= 6.5 and not s['raw']['중립 처리(1)']: L.append(f'빚과 단기 자금. 안정성이 13점 만점에 {pts(safe)}점이다.')
    if not bank and a['op'] > 0 and a['ni'] <= 0: L.append('영업이익은 났는데 순손실인 까닭.')
    if a['biz']['rsk'] <= 2: L.append(f"위 ‘위험’에 적은 내용. 위험 점수가 6점 만점에 {a['biz']['rsk']:.0f}점이다.")
    if not bank and a['op'] > 0 and x['fc'][1] <= 1e-9: L.append(f"투자 부담. 설비투자를 하고 나면 매출의 {pct(-x['fc'][0])}만큼 현금이 모자란다.")
    if x['per'][0] and x['per'][1] <= 1e-9: L.append(f"주가 수준. PER {show(s, 'per', x['per'][0])}는 0점 기준인 {rule(s, 'per', x['per'][3])}보다 높다.")
    if not bank and isinstance(x['og'][0], float) and x['og'][0] < -.1: L.append(f"영업이익이 {pct(-x['og'][0])} 줄어든 까닭.")
    if s['t'] >= GB and s['a'] >= GB and len(L) < 2: L.append('사업 점수의 근거. 판단이 섞인 30점이라 아래 사업보고서 원문으로 확인하는 편이 좋다.')
    if d >= 5 and not a['drop'] and len(L) < 3: L.append('최근 이익이 평년보다 적은 까닭. 회복되면 3년 평균 쪽 점수에 가까워진다.')
    if not L:
        k = min([*x, *a['biz']], key=lambda k: x[k][1] - x[k][2] if k in x else a['biz'][k] - BMAX[k])
        L.append(f"{label(s, k)}. 지금 {show(s, k, x[k][0])}이고 여기서 {pts(x[k][2] - x[k][1])}점을 잃었다. 다음 실적에서 나아지는지 본다." if k in x else f"{NAME[k]}. 여기서 {pts(BMAX[k] - a['biz'][k])}점을 잃었다. 다음 보고서에서 달라지는지 본다.")
    return L[:3]

# 계산표에 이자 지급액이 빈 네 회사를 DART의 연결 현금흐름표와 주석에서 다시 확인한 값(2026-12-30 확인, 억원)
#   이름: (2025년, 2026년 1~9월, 2025년 1~9월, 이름표)
INTEREST = {'효성중공업': (533.86, 301.07, 432.83, '이자납부'), '한화시스템': (299.03, 766.74, 194.79, '이자지급'), '현대오토에버': (None, 90.55, 88.20, '이자비용'), '케어젠': (None, 0, 0, '이자비용')}

def recheck(s):
    """이자를 바로잡은 (배율, 점수, 총점). 계산표가 비어 있지 않거나 확인한 값이 없으면 None"""
    x = s['now']['item'].get('ic')
    if not x or x[0] != '자료 없음' or s['name'] not in INTEREST: return None
    year, now, before, _ = INTEREST[s['name']]
    q = s['now']['op'] / (year + now - before) if year else num(s['raw']['영업이익 2026년 1~9월']) / now if now else None   # 연간 값이 없으면 1~9월끼리 견준다
    got = x[2] if q is None else line(q, x[3], x[4], x[2]); return q, got, s['now']['total'] - x[1] + got

def special(s):
    """이 종목만 다르게 계산한 것"""
    r, L = s['raw'], []; cut = num(r['PER·ROE에서 뺀 중단영업손익'])
    if s['typ'] != '일반': L.append(f"금융회사라 부채비율과 영업현금흐름 대신 {CAPNAME[s['typ']]}과 주주환원을 보는 별도 기준으로 계산했다.")
    if cut: L.append(f"지배주주순이익에 들어 있는 일회성 중단영업{'이익' if cut > 0 else '손실'} {won(cut)}을 빼고 PER과 ROE를 계산했다.")
    if r['전년 1~9월에 더한 합병 매출']: L.append(f"합병한 HD현대미포의 매출 {won(r['전년 1~9월에 더한 합병 매출'])}을 전년 실적에 더해 매출 증가율을 계산했다.")
    if r['중립 처리(1)'] == 1: L.append('할부금융 자회사가 연결돼 부채비율, 이자보상배율, 현금흐름 세 항목은 배점의 절반을 줬다.')
    if s['name'] == 'SK스퀘어': L.append('지분법이익을 매출에 포함했다.')
    if s['name'] == 'LG에너지솔루션': L.append('매출에 보조금 같은 기타영업수익을 포함했다.')
    ic = s['now']['item'].get('ic')
    if ic and ic[0] == '자료 없음':
        t, fix = f'계산표에 이자 지급액이 비어 있어 이자보상배율이 만점({ic[2]}점)으로 처리됐다.', recheck(s)
        if not fix: t += ' 실제보다 높을 수 있다.'
        elif fix[0] is None: t += ' DART 분기보고서의 현금흐름표와 주석에도 이자비용이 나오지 않아 만점이 맞다.'
        else:
            year, now, before, name = INTEREST[s['name']]
            t += f' DART 연결 현금흐름표의 {name} 금액(최근 4개 분기 {won(year + now - before)})으로 계산하면 {times(fix[0])}' if year else f' 현금흐름표에는 이자 지급액이 따로 없다. 주석의 {name}(2026년 1~9월 {won(now)})으로 어림하면 1~9월 영업이익이 이자의 {times(fix[0])}'
            t += '여서 만점이 맞다.' if fix[1] >= ic[2] else f'이고 {pts(fix[1])}점이다.'
        L.append(t)
    return L

def explain(s):
    """종목 하나의 점수 풀이"""
    a, b = s['now'], s['avg']; up, down = reasons(s); n = len(s['peers'])
    first = f"총점 {s['t']:.1f}점은 재무 {pts(a['fin'])}점(70점 만점)과 사업 {pts(a['bs'])}점(30점 만점)을 더한 값이다." if not a['drop'] else f"재무 {pts(a['fin'])}점과 사업 {pts(a['bs'])}점을 더한 {pts(a['fin'] + a['bs'])}점에서, 3분기 이익이 급락해 {a['drop']:.0f}점을 빼고 {s['t']:.1f}점이 됐다."
    where = f" 순위는 100종목 중 {s['rank']}위, {s['mkt']} 50종목 중 {s['mrank']}위" + (f", {s['sec']} {n}종목 중 {s['srank']}위다." if n > 1 else '다.')
    if n >= 3: where += f" {s['sec']} 평균은 {pts(sum(x['now']['total'] for x in s['peers']) / n)}점이다."
    li = lambda L: ''.join(f'<li><b>{p}</b><span><strong>{esc(k)}</strong> {glue(esc(t))}</span></li>' for k, p, t in L)
    rows, now = [], bycat(a); group = {c: [k for k in a['item'] if CAT[k] == c] for c in CATS[:-1]} | {'사업': list(a['biz'])}
    title = lambda c: {'안정성': '건전성', '현금흐름': '주주환원'}.get(c, c) if s['typ'] != '일반' else c
    head = lambda c, k: f'<td class="cg" rowspan="{len(group[c])}"><b>{title(c)}</b><small>{pts(now[c])}/{FULL[c]}</small></td>' if group[c][0] == k else ''
    for c in CATS[:-1]:
        for k in group[c]:
            x, y = a['item'][k], b['item'][k]; same = abs(y[1] - x[1]) < .05 and show(s, k, x[0]) == show(s, k, y[0])
            rows.append(f'<tr{" class=fr" if group[c][0] == k else ""}>{head(c, k)}<th scope="row">{esc(label(s, k))}</th><td>{esc(show(s, k, x[0]))}</td><td class="st">{rule(s, k, x[3])} → {rule(s, k, x[4])}</td><td class="got"><i style="--w:{x[1] / x[2] * 100:.0f}%"></i><b>{pts(x[1])}</b><small>/{x[2]:g}</small></td>'
                        + ('<td class="sm" colspan="2">같음</td>' if same else f'<td>{esc(show(s, k, y[0]))}</td><td class="av">{pts(y[1])}</td>') + '</tr>')
    for k, v in a['biz'].items():
        rows.append(f'<tr{" class=fr" if k == "pos" else ""}>{head("사업", k)}<th scope="row">{NAME[k]}</th><td class="bd" colspan="2">{esc(band(k, v))}</td><td class="got"><i style="--w:{v / BMAX[k] * 100:.0f}%"></i><b>{pts(v)}</b><small>/{BMAX[k]}</small></td><td class="sm" colspan="2">같음</td></tr>')
    if a['drop']: rows.append(f'<tr class=fr><td class="cg"><b>조정</b></td><th scope="row">최근 분기 급락</th><td class="bd" colspan="2">3분기 영업이익 × 4가 최근 4개 분기의 절반 미만</td><td class="got"><b>−{pts(a["drop"])}</b></td><td class="sm" colspan="2">적용 안 함</td></tr>')
    note, fix = special(s), recheck(s); wrong = ''
    if fix and fix[1] < a['item']['ic'][2]:
        g2 = letter(fix[2]); wrong = f"<p class=\"flag\">이 총점은 이자보상배율 때문에 약 {a['item']['ic'][1] - fix[1]:.0f}점 높게 계산돼 있다. 바로잡으면 {pts(fix[2])}점" + (f', {g2}등급이다.' if g2 != s['grade'] else '이다.') + '</p>'
    return (f'<div class="why"><h4>점수 풀이</h4><p>{glue(esc(first + where))}</p>{wrong}<div class="pm"><div><h5>점수를 받친 곳</h5><ul>{li(up) or "<li><span>배점의 40%를 넘긴 항목이 없다</span></li>"}</ul></div><div><h5>점수를 잃은 곳</h5><ul class="mi">{li(down)}</ul></div></div>'
            f'<dl class="wd"><dt>3년 평균 이익이면</dt><dd>{glue(esc(shift(s)))}</dd><dt>먼저 확인할 것</dt><dd><ul>{"".join("<li>" + glue(esc(t)) + "</li>" for t in checks(s))}</ul></dd>' + (f'<dt>다르게 계산한 것</dt><dd>{glue(esc(" ".join(note)))}</dd>' if note else '') + '</dl>'
            f'<div class="scroll"><table class="itb"><thead><tr><th class="cg">구분</th><th>항목</th><th>값</th><th class="st">0점 → 만점</th><th>점수</th><th colspan="2">3년 평균 이익이면</th></tr></thead><tbody>{"".join(rows)}</tbody><tfoot><tr class=fr><td class="cg"></td><th scope="row">총점</th><td></td><td class="st"></td><td class="got"><b>{s["t"]:.1f}</b></td><td></td><td class="av">{s["a"]:.1f}</td></tr></tfoot></table></div></div>')

# ── 3. 제목 아래에 붙일 설명 ──────────────────────────────────────────────
mean = lambda L: sum(L) / len(L)
def median(L):
    L = sorted(L); n = len(L); return L[n // 2] if n % 2 else (L[n // 2 - 1] + L[n // 2]) / 2
of = lambda name: next(s for s in S if s['name'] == name)
go = lambda name, text=None: f'<a href="#{of(name)["code"]}">{esc(text or name)}</a>'
ONE = {k: mean([bycat(s['now'])[k] for s in S]) for k in CATS}
ASK = dict(수익성=('돈을 잘 버나', 'ROE, 영업이익률'), 성장성=('커지고 있나', '매출과 영업이익이 늘어난 정도'), 안정성=('빚을 견디나', '부채비율, 유동비율, 이자보상배율'), 현금흐름=('번 돈이 실제로 들어오나', '영업으로 들어온 현금, 설비투자 뒤 남은 현금'),
           가치평가=('주가가 비싸지 않나', 'PER, PBR, 배당수익률'), 사업=('사업이 튼튼하고 계획이 구체적인가', '시장지위, 매출가시성, 성장계획, 위험'))

def what(book):
    """점수의 뜻, 계산 예, 두 점수를 함께 보는 법"""
    six = ''.join(f'<li><b>{c}</b><span><strong>{ASK[c][0]}</strong><small>{ASK[c][1]}</small></span><span class="e-ln"><i style="width:{FULL[c] / 30 * 100:.0f}%"><b style="width:{ONE[c] / FULL[c] * 100:.0f}%"></b></i></span><em>{pts(ONE[c])}<small>/{FULL[c]}점</small></em></li>' for c in CATS)
    k = of('KT&G'); v, got, full, zero, best = k['now']['item']['per']; at = got / full * 100
    axis = f'<div class="e-ax" role="img" aria-label="PER {zero}배는 0점, {best}배는 {full}점, KT&amp;G의 {v:.1f}배는 {pts(got)}점"><p style="left:{at:.1f}%">KT&amp;G {v:.1f}배<b>{pts(got)}점</b></p><div><i style="width:{at:.1f}%"></i><u style="left:{at:.1f}%"></u></div><ul><li>{zero}배<b>0점</b></li><li>{best}배<b>{full}점</b></li></ul></div>'
    z = of('삼성전자'); a, b = z['now'], z['avg']; ca, cb = bycat(a), bycat(b); sh = lambda one, key: show(z, key, one['item'][key][0])
    why = dict(수익성=f"ROE {sh(a, 'roe')} → {sh(b, 'roe')}, 영업이익률 {sh(a, 'opm')} → {sh(b, 'opm')}", 성장성=f"1~9월 영업이익 전년의 {sh(a, 'og')} → {pct(-b['item']['og'][0])} 감소", 안정성='자산과 부채는 지금 값을 그대로 쓴다',
               현금흐름=f"설비투자 뒤 남은 현금이 매출의 {sh(a, 'fc')} → {sh(b, 'fc')}", 가치평가=f"PER {sh(a, 'per')} → {sh(b, 'per')}", 사업='이익과 관계없는 점수다')
    sam = ''.join(f'<tr><th scope="row">{c}<small>/{FULL[c]}</small></th><td><b>{pts(ca[c])}</b></td><td class="e-a">{pts(cb[c])}</td><td class="e-t">{why[c]}</td></tr>' for c in CATS)
    hi = lambda x: x >= GB; box = [[s for s in S if hi(s['t']) == p and hi(s['a']) == q] for q in (True, False) for p in (True, False)]
    both, only_a, only_t, none = box[0], box[1], box[2], box[3]
    diff = [round(s['a'] - s['t'], 1) for s in S]; grow = mean([bycat(s['avg'])['성장성'] - bycat(s['now'])['성장성'] for s in S]); move = mean([s['avg']['total'] - s['now']['total'] for s in S])
    big = lambda L, n=3: '<wbr>'.join(f'<span class="nw">{go(s["name"])}{"·" if i < n - 1 else ""}</span>' for i, s in enumerate(sorted(L, key=lambda s: -s['raw']['시총(우선주 포함)'])[:n]))
    G = {q: [s for s in S if s['grade'] == q] for q in 'ABCDE'}; cut = f'A는 {GA}점, B는 {GB}점, C는 {GC}점, D는 {GD}점 이상이고 그 아래가 E다.'
    share = {q: {c: mean([bycat(s['now'])[c] for s in G[q]]) / FULL[c] * 100 for c in CATS} for q in G}
    gap = lambda p, q: max(CATS, key=lambda c: share[p][c] - share[q][c])
    apart = (f"A와 B, B와 C는 {gap('A', 'B')}에서 가장 크게 갈리고" if gap('A', 'B') == gap('B', 'C') else f"A와 B는 {gap('A', 'B')}, B와 C는 {gap('B', 'C')}에서 가장 크게 갈리고") + f", C와 D는 {gap('C', 'D')}, D와 E는 {gap('D', 'E')}에서 갈린다."
    a_, b_ = share['A']['가치평가'], share['B']['가치평가']; cheap = f'가치평가는 A등급이 {a_:.0f}%로 B등급({b_:.0f}%)보다 낮다. 등급이 높다고 주가가 싼 것은 아니다.' if a_ < b_ else f'가치평가는 A등급도 {a_:.0f}%만 받았다.'
    heat = ''.join(f'<tr><th scope="row"><span class="gr g{q}">{q}</span><small>{len(G[q])}종목</small></th>' + ''.join(f'<td><span style="--p:{share[q][c] * .42:.0f}%">{share[q][c]:.0f}</span></td>' for c in CATS) + '</tr>' for q in G)
    rank = lambda s, d: abs(sum(x is not s and x['now']['total'] > s['now']['total'] for x in S) - sum(x is not s and x['now']['total'] > s['now']['total'] + d for x in S))
    step = median([rank(s, d) for s in S for d in (3, -3)]); turn = [sum(letter(s['now']['total'] + d) != letter(s['now']['total']) for s in S) for d in (3, -3)]
    p, q = of('셀트리온'), of('SK텔레콤'); cp, cq = bycat(p['now']), bycat(q['now']); bio = [s for s in G['E'] if s['sec'] == '신약 개발']
    g_ = lambda t: glue(t)
    return f'''<section class="band soft" id="what"><h2>투자가능점수는 여섯 질문으로 매긴 100점 만점의 점수다</h2>
<p>종목마다 아래 여섯 가지를 물었다. 앞의 다섯 질문은 공시된 숫자로 계산했고(70점), 마지막 질문은 사업보고서를 읽고 매겼다(30점).</p>
<p>점수가 높다는 것은 여섯 질문에 대체로 좋은 답이 나왔다는 뜻이다. 주가가 오른다는 뜻은 아니다. 점수가 높은 종목이 실제로 더 올랐는지 확인한 결과는 이 레포트에 없다.</p>
<p class="src">막대 전체가 배점이고 파란 부분이 100종목의 평균 점수다.</p><ul class="e-six">{six}</ul><p class="src">은행·보험·증권 {sum(s['typ'] != '일반' for s in S)}곳은 안정성 대신 건전성, 현금흐름 대신 주주환원을 본다.</p>
<div class="two e-gap"><div><h3>항목 하나의 점수를 매기는 법</h3><p>항목마다 0점 기준과 만점 기준이 있다. 값이 두 기준 사이 어디에 있는지에 비례해 점수를 준다. {go('KT&G', 'KT&G')}의 PER이라면 이렇다.</p>{axis}
<p>{g_(f'({zero} − {v:.1f}) ÷ ({zero} − {best}) × {full} = {pts(got)}점이다. PER이 {best}배보다 더 낮아도 {full}점을 넘지 않고, {zero}배보다 높아도 0점 아래로 내려가지 않는다. 그래서 한 항목이 아무리 좋아도 혼자서 총점을 끌어올리지 못한다.')} 항목별 기준은 <a href="#how">계산 방법</a>에 있다.</p></div>
<div><h3>예: 삼성전자의 {z['t']:.1f}점과 {z['a']:.1f}점</h3><p>{g_(f"같은 회사도 어느 해의 이익을 넣느냐에 따라 점수가 달라진다. {z['t']:.1f}점은 최근 4개 분기 이익으로, {z['a']:.1f}점은 2023~2025년 평균 이익으로 계산했다.")}</p>
<div class="scroll"><table class="e-sam"><thead><tr><th>질문</th><th>최근<br>이익</th><th>3년<br>평균</th><th class="e-t">달라진 까닭</th></tr></thead><tbody>{sam}</tbody><tfoot><tr><th scope="row">총점</th><td><b>{z['t']:.1f}</b></td><td class="e-a">{z['a']:.1f}</td><td class="e-t"></td></tr></tfoot></table></div></div></div>
<div class="two e-gap"><div><h3>점수가 두 개인 까닭</h3><p>{g_(f"100종목 가운데 {sum(s['now']['op'] > s['avg']['op'] for s in S)}개는 최근 4개 분기 영업이익이 2023~2025년 평균보다 많다. 최근 이익만 보면 지금이 가장 좋은 때인 회사가 위로 올라온다. 그래서 이익이 평년 수준으로 돌아갔을 때의 점수를 함께 적었다. {GB}점을 기준으로 나누면 이렇다.")}</p>
<table class="e-box"><thead><tr><td></td><th>최근 이익 기준<br>{GB}점 이상</th><th>최근 이익 기준<br>{GB}점 미만</th></tr></thead><tbody><tr><th scope="row">3년 평균 기준<br>{GB}점 이상</th><td class="on"><b>{len(both)}<small>개</small></b>이익이 평년 수준이어도 점수를 지킨다. <a href="#both">먼저 볼 후보</a>다.</td><td><b>{len(only_a)}<small>개</small></b>{'·'.join(go(s['name']) for s in only_a)}. 3분기 이익이 급락해 {PENALTY:.0f}점이 빠졌다.</td></tr>
<tr><th scope="row">3년 평균 기준<br>{GB}점 미만</th><td><b>{len(only_t)}<small>개</small></b>지금 이익이 이어질지에 달렸다. {big(only_t)} 등이다.</td><td><b>{len(none)}<small>개</small></b>점수를 잃은 까닭이 나아지는지부터 본다.</td></tr></tbody></table>
<p>{g_(f"3년 평균 점수는 원래 조금 낮게 나온다. {sum(d < 0 for d in diff)}개가 낮아졌고 100종목 평균으로 {pts(-move)}점 내려갔는데, 그 가운데 {pts(-grow)}점이 성장성에서 나왔다. 성장성은 3년 평균을 2025년 실적과 견줘 매기는데, 성장한 회사일수록 그 평균이 2025년보다 작기 때문이다. 그러니 낮아졌다는 사실보다 얼마나 낮아졌는지를 본다. 15점 넘게 내려간 종목은 {sum(d < -15 for d in diff)}개다.")}</p></div>
<div><h3>등급마다 어디가 다른가</h3><p>{g_(f"{cut} 표의 숫자는 배점의 몇 %를 받았는지다. {apart} {cheap}")}</p>
<div class="scroll"><table class="e-heat"><thead><tr><th>등급</th>{''.join(f'<th>{c}</th>' for c in CATS)}</tr></thead><tbody>{heat}</tbody></table></div></div></div>
<div class="two e-gap"><div><h3>종목을 볼 때의 순서</h3><ol class="e-ol">
<li><b>등급과 두 점수를 함께 본다</b>최근 이익 점수만 높고 3년 평균 점수가 많이 낮으면, 지금 이익이 얼마나 이어질지가 핵심이다.</li>
<li><b>종목을 눌러 ‘점수 풀이’를 읽는다</b>어디서 점수를 받고 어디서 잃었는지, 무엇부터 확인할지 적어 두었다.</li>
<li><b>잃은 까닭이 잠깐인지 계속될지 따진다</b>공장을 짓느라 현금이 모자란 회사와 장사가 안돼 모자란 회사는 점수가 같아도 뜻이 다르다. 사업보고서에서 확인한다.</li>
<li><b>같은 업종끼리 견준다</b>이익률과 PER은 업종마다 수준이 다르다. <a href="#list">순위 목록</a>에서 업종을 고르면 그 업종만 보인다.</li>
<li><b>다음 실적이 나오면 다시 계산한다</b><a href="{book}">엑셀 계산표</a>의 원자료 시트에 새 숫자를 넣으면 점수와 순위가 바뀐다.</li></ol></div>
<div><h3>잘못 읽기 쉬운 곳</h3><ul class="note">
<li><b>순위 몇 계단은 뜻이 작다</b>{g_(f'총점이 3점 달라지면 100종목 순위는 보통 {step:g}계단쯤 움직이고, {min(turn)}~{max(turn)}개는 등급이 바뀐다. 사업 30점은 판단이 섞여 있어 이 정도는 매기는 사람에 따라 달라질 수 있다.')}</li>
<li><b>총점이 같아도 회사는 다르다</b>{go('셀트리온')}은 {p['t']:.1f}점, {go('SK텔레콤')}은 {q['t']:.1f}점이다. {g_(f"셀트리온은 성장성 15점을 모두 받고 가치평가에서 {pts(cp['가치평가'])}점에 그쳤다. SK텔레콤은 성장성이 {pts(cq['성장성'])}점, 가치평가가 {pts(cq['가치평가'])}점이다.")}</li>
<li><b>PER이 낮다고 늘 싼 것은 아니다</b>{g_(f"경기를 타는 회사는 이익이 가장 좋을 때 PER이 가장 낮다. 삼성전자의 PER {sh(a, 'per')}는 3년 평균 이익으로 계산하면 {sh(b, 'per')}다.")}</li>
<li><b>점수가 낮다고 나쁜 회사는 아니다</b>{g_(f"신약 개발사는 아직 이익이 없어 재무 점수를 받기 어렵다. E등급 {len(G['E'])}개 가운데 {len(bio)}개가 신약 개발사다. 임상이 성공할지는 이 점수에 들어 있지 않다.")}</li></ul>
<p class="src">점수에 들어 있지 않은 것은 <a href="#lim">주의할 점</a>에 더 적었다.</p></div></div></section>
'''

# ── 4. 계산 방법에 붙일 항목 풀이 ─────────────────────────────────────────
def sector(name, key):
    """업종의 가운데값과 회사 수"""
    X = [s['now']['item'][key][0] for s in S if s['sec'] == name and s['typ'] == '일반']; return median(X), len(X)
_beauty, _car, _ship = sector('의료미용', 'opm'), sector('자동차', 'opm'), sector('조선', 'de')
_blank = [s for s in S if s['now']['item'].get('ic', ('',))[0] == '자료 없음']; _over = [(s, recheck(s)) for s in _blank if recheck(s) and recheck(s)[1] < 5]; _fine = [s['name'] for s in _blank if recheck(s) and recheck(s)[1] >= 5]
_ic = '' if not _blank else f' 계산표에 이자 지급액이 비어 있는 {len(_blank)}곳도 만점으로 처리돼 있어 DART에서 다시 확인했다.' + (f' {"·".join(_fine)}은 만점이 맞다.' if _fine else '') + ''.join(f' <a href="#{s["code"]}">{s["name"]}</a>은 {pts(f[1])}점이어야 해서 총점이 {s["t"]:.1f}점이 아니라 {pts(f[2])}점({letter(f[2])}등급)이다.' for s, f in _over)
READ = [('roe', '자본(주주가 넣은 돈과 쌓아 둔 이익)으로 1년 동안 몇 %를 벌었나.', '빚을 많이 쓰면 높아진다. 부채비율과 함께 본다.'),
        ('opm', '매출에서 본업의 비용을 모두 빼고 몇 %가 남았나.', f'업종마다 수준이 다르다. 의료미용 {_beauty[1]}곳의 가운데값은 {pct(_beauty[0])}, 자동차 {_car[1]}곳은 {pct(_car[0])}다. 같은 업종끼리 견준다.'),
        ('sg', '올해 1~9월 매출이 작년 같은 기간보다 얼마나 늘었나.', '회사를 사들이거나 제품 가격이 올라도 늘어난다. 많이 팔아서 늘었는지 확인한다.'),
        ('sc', '2023년부터 2025년까지 매출이 해마다 평균 얼마나 컸나.', '한 해만 크게 뛴 회사를 걸러 준다. 2023년이 유난히 나빴던 회사는 높게 나온다.'),
        ('og', '올해 1~9월 영업이익이 작년 같은 기간보다 얼마나 늘었나.', '적자에서 흑자로 돌아서면 5점, 적자가 줄면 2점, 적자로 돌아서거나 적자가 커지면 0점이다. 작년 이익이 아주 작았으면 조금만 벌어도 몇 배로 나온다.'),
        ('de', '빚이 자본의 몇 %인가. 낮을수록 점수가 높다.', f'조선사는 배를 짓기 전에 받은 계약금도 부채로 잡혀 높게 나온다. {_ship[1]}곳의 가운데값이 {pct(_ship[0], 0)}다.'),
        ('cu', '1년 안에 현금이 될 자산이 1년 안에 갚을 돈의 몇 %인가.', '팔리지 않는 재고가 쌓여도 높게 나온다.'),
        ('ic', '영업이익으로 이자를 몇 번 낼 수 있나.', '1배 아래면 벌어서 이자를 다 내지 못한다. 영업적자면 0점, 이자가 없으면 만점이다.' + _ic),
        ('oc', '장부에 적힌 이익이 실제 현금으로 들어왔나.', '매출이 빠르게 늘면 외상값과 재고가 먼저 늘어 잠시 낮게 나온다.'),
        ('fc', '설비투자까지 하고 남은 현금이 매출의 몇 %인가.', '공장을 짓는 해에는 마이너스가 되기 쉽다. 투자한 뒤 매출이 느는지 본다.'),
        ('fp', '2023년, 2024년, 2025년, 최근 4개 분기 가운데 몇 번 현금이 남았나.', '한 해의 우연이 아닌지 보는 항목이다.'),
        ('per', '시가총액이 1년 순이익의 몇 배인가. 낮을수록 점수가 높다.', '경기를 타는 회사는 이익이 가장 좋을 때 가장 낮다. 순손실이면 0점이다.'),
        ('pbr', '시가총액이 자본의 몇 배인가. 낮을수록 점수가 높다.', '공장보다 기술이나 브랜드로 버는 회사는 자본이 작아 높게 나온다.'),
        ('dy', '지금 주가로 사면 2025년 배당이 몇 %인가.', '배당 대신 투자나 자사주 매입에 돈을 쓰는 회사는 낮게 나온다.')]
READB = [('pos', '같은 시장에서 몇 번째 회사인가.', '앞선 회사일수록 가격을 지키고 주문을 먼저 받기 쉽다. 점유율은 대부분 회사가 스스로 밝힌 값이다.'),
         ('vis', '앞으로의 매출이 얼마나 정해져 있나.', '받아 둔 주문이나 장기계약이 많으면 높고, 그때그때 주문을 받으면 낮다.'),
         ('gro', '투자와 신제품 계획에 금액, 시점, 생산능력이 적혀 있고 실행 중인가.', '계획이 그대로 이뤄진다는 뜻은 아니다. 계획이 얼마나 구체적인지만 본다.'),
         ('rsk', '한 고객이나 제품에 기대는지, 제품 가격·환율·정책에 흔들리는지, 적자나 소송이 있는지.', '6점에서 위험마다 1~3점을 뺀다. 점수가 높을수록 위험이 적다.')]
READF = [('roe', '자본으로 1년 동안 몇 %를 벌었나.', '일반 기업에서 ROE와 영업이익률로 나눠 보는 15점을 ROE 하나로 본다.'),
         ('nig', '올해 1~9월 순이익이 작년 같은 기간보다 얼마나 늘었나.', '금리와 증시에 따라 크게 움직인다.'),
         ('nic', '2023년부터 2025년까지 순이익이 해마다 평균 얼마나 컸나.', '한 해만 크게 뛴 회사를 걸러 준다.'),
         ('cap', '큰 손실이 나도 버틸 자본이 있나.', '은행은 BIS 총자본비율, 보험은 K-ICS 비율, 증권은 순자본비율이다. 모두 감독 규정에 따라 계산하는 값이다.'),
         ('qual', '자산이 나빠지고 있지 않나.', '은행은 떼일 위험이 큰 대출의 비율인 고정이하여신비율을, 보험과 증권은 자본비율이 2025년 말보다 오르내린 폭을 본다.'),
         ('ry', '배당과 자사주 매입을 합하면 시가총액의 몇 %인가.', '주가가 낮을수록 높게 나온다.'),
         ('rr', '번 돈의 몇 %를 주주에게 돌려줬나.', '2025년에 쓴 배당과 자사주 매입액을 2025년 순이익으로 나눈다.'),
         ('per', '시가총액이 1년 순이익의 몇 배인가. 낮을수록 점수가 높다.', '일반 기업보다 엄격하게 20배를 0점, 6배를 만점으로 본다.'),
         ('pbr', '시가총액이 자본의 몇 배인가. 낮을수록 점수가 높다.', '1배보다 낮으면 장부에 적힌 자본보다 싸게 거래된다는 뜻이다.')]

def items():
    """항목마다 무엇을 보나"""
    gen, fin = [s for s in S if s['typ'] == '일반'], [s for s in S if s['typ'] != '일반']; facts = lambda L: '<span>' + ''.join(f'<i>{t}</i>' for t in L) + '</span>'
    def row(k, ask, care, group):
        X = [s['now']['item'][k] for s in group]; V = [x[0] for x in X if isinstance(x[0], (int, float))]; points, zero, best = X[0][2:]; one = group[0]
        if group is fin and k in ('cap', 'qual'): fact = []; unit = '회사 유형마다 기준이 다르다'
        else:
            w = abs(best - zero) / points
            unit = '1점 차이 ' + (f'{w:.0f}회' if k == 'fp' else f'{round(w, 2):g}배' if k in ('per', 'pbr', 'ic', 'oc') else f'{round(w * 100, 1):g}%p')
            fact = [f'가운데값 {show(one, k, median(V)) if k != "fp" else f"{median(V):.0f}회"}' + (f'({len(V)}곳)' if len(V) < len(X) else '')]
        fact += [f'만점 {sum(x[1] >= x[2] - 1e-9 for x in X)}곳, 0점 {sum(x[1] <= 1e-9 for x in X)}곳', unit]
        name = {**NAME, 'cap': '규제 자본비율', 'qual': '자산건전성'}[k]
        return f'<li><b>{name}<small>{points:g}점</small></b><p><strong>{ask}</strong> {care}</p>{facts(fact)}</li>'
    biz = lambda k, ask, care: f'<li><b>{NAME[k]}<small>{BMAX[k]}점</small></b><p><strong>{ask}</strong> {care}</p>{facts([f"평균 {pts(mean([s['now']['biz'][k] for s in S]))}점", f"최저 {min(s['now']['biz'][k] for s in S):.0f}점, 최고 {max(s['now']['biz'][k] for s in S):.0f}점"])}</li>'
    bank = [s['raw']['부채총계 2026.9'] / s['raw']['자본총계 2026.9'] for s in fin if s['typ'] == '은행']
    return (f'<div class="e-gap"><h3>항목마다 무엇을 보나</h3><p>항목마다 100종목의 실제 값을 함께 적었다. 가운데값은 일반 기업 {len(gen)}곳을 줄 세웠을 때 한가운데 있는 값이다. 괄호 안의 수는 적자처럼 값을 계산할 수 없는 회사를 뺀 회사 수다. ‘1점 차이’는 점수가 1점 달라지는 데 필요한 값의 차이다.</p>'
            f'<ul class="e-it">{"".join(row(*t, gen) for t in READ)}</ul><h3 class="e-h">사업 점수 네 항목</h3><ul class="e-it">{"".join(biz(*t) for t in READB)}</ul>'
            f'<h3 class="e-h">은행·보험·증권 {len(fin)}곳에 쓴 항목</h3><p>{glue(f"은행은 고객이 맡긴 예금이 부채로 잡힌다. 여기 있는 은행 {len(bank)}곳의 부채비율은 {pct(min(bank), 0)}에서 {pct(max(bank), 0)} 사이여서 일반 기업의 기준을 쓸 수 없다.")}</p><ul class="e-it">{"".join(row(*t, fin) for t in READF)}</ul></div>')

# ── 5. HTML에 붙이기 ──────────────────────────────────────────────────────
CSS = """/* 설명 시작 */
.e-gap{margin-top:clamp(38px,4vw,58px)}.e-h{margin-top:40px}.e-six{border-top:2px solid var(--ink);margin-top:10px}.e-six li{display:grid;grid-template-columns:4.6em minmax(0,1.1fr) minmax(0,1.5fr) 7.2em;gap:4px 24px;align-items:center;padding:11px 0;border-bottom:1px solid var(--line)}.e-six li>b{font-size:17px}.e-six strong{display:block;font-size:16px;line-height:1.45}.e-six small{font-size:13.5px;line-height:1.5;color:var(--mut)}.e-six span small{display:block;margin-top:1px}.e-ln i{display:block;height:14px;border-radius:4px;background:var(--trk);overflow:hidden}.e-ln b{display:block;height:100%;background:var(--no)}.e-six em{font:700 19px/1.3 var(--hd);font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}.e-six em small{font-weight:400;margin-left:2px}
.e-ax{padding:52px 0 0;margin:20px 0 24px;position:relative}.e-ax p{position:absolute;top:0;transform:translateX(-50%);margin:0;font-size:14px;line-height:1.35;text-align:center;white-space:nowrap}.e-ax b{display:block;font:700 19px/1.25 var(--hd)}.e-ax div{height:14px;border-radius:4px;background:var(--trk);position:relative}.e-ax i{display:block;height:100%;border-radius:4px 0 0 4px;background:var(--no)}.e-ax u{position:absolute;top:-5px;bottom:-5px;width:3px;margin-left:-1.5px;border-radius:2px;background:var(--ink)}.e-ax ul{display:flex;justify-content:space-between;font-size:14px;line-height:1.35;color:var(--mut);margin-top:9px}.e-ax li+li{text-align:right}.e-ax li b{font-size:16px;color:var(--ink)}
.e-sam th[scope=row] small{color:var(--mut);margin-left:3px}.e-sam .e-t{text-align:left;white-space:normal;padding-left:14px;font-size:14.5px;line-height:1.5}.e-sam thead th{line-height:1.35;vertical-align:bottom}.e-a{color:var(--mut)}tfoot th,tfoot td{border-bottom:0;font-weight:700;padding-top:10px}
.e-box{table-layout:fixed;margin:14px 0 18px;border-top:2px solid var(--ink)}.e-box th,.e-box td{white-space:normal;text-align:left;vertical-align:top;padding:12px 14px;font-size:14.5px;line-height:1.55}.e-box thead td{width:7.6em}.e-box thead th,.e-box th[scope=row]{font-size:13.5px;font-weight:600;color:var(--mut);line-height:1.5}.e-box th[scope=row]{padding-left:0}.e-box td b{display:block;font:700 30px/1.15 var(--hd);margin-bottom:5px}.e-box td b small{font-size:.5em;margin-left:2px}.e-box .on{background:var(--trk)}.e-box th+td,.e-box td+th,.e-box td+td{border-left:1px solid var(--line)}
.e-heat{table-layout:fixed}.e-heat th,.e-heat td{text-align:center;padding:4px 3px;border:0}.e-heat thead th{padding-bottom:8px}.e-heat th:first-child{text-align:left;width:6.6em;padding-right:10px}.e-heat th small{display:inline-block;vertical-align:middle;margin-left:9px;font-size:13px;line-height:1.4;color:var(--mut)}.e-heat .gr{vertical-align:middle}.e-heat td span{display:block;padding:13px 0;border-radius:4px;font-weight:600;background:color-mix(in srgb,var(--no) var(--p),var(--bg))}
.e-ol{counter-reset:s;border-top:2px solid var(--ink)}.e-ol li{counter-increment:s;position:relative;padding:11px 0 11px 34px;border-bottom:1px solid var(--line);font-size:15.5px;line-height:1.65}.e-ol li::before{content:counter(s);position:absolute;left:0;top:10px;font:700 19px/1.4 var(--hd);color:var(--acc)}.e-ol b{display:block}
.e-it{border-top:2px solid var(--ink);margin-top:14px}.e-it li{display:grid;grid-template-columns:12.5em minmax(0,1fr) 12.5em;gap:4px 28px;padding:12px 0;border-bottom:1px solid var(--line);align-items:start}.e-it li>b{font-size:16px;line-height:1.5}.e-it b small{display:block;font-weight:400;font-size:13.5px;color:var(--mut)}.e-it p{margin:0;font-size:15.5px;line-height:1.65;max-width:none}.e-it strong{font-weight:600}.e-it i{display:block;font-style:normal}.e-it span{font-size:13.5px;line-height:1.6;color:var(--mut);font-variant-numeric:tabular-nums}
.why{grid-column:1/-1;background:var(--soft);border-radius:12px;padding:20px clamp(16px,2vw,26px) 14px}.why h4{margin:0 0 6px;font:700 18px/1.4 var(--hd)}.why>p{font-size:15.5px;max-width:none}.why .flag{margin:-4px 0 16px}.why h5{margin:0;padding-bottom:7px;font-size:14px;line-height:1.5;border-bottom:2px solid var(--ink)}.pm{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px 40px}.pm li{display:grid;grid-template-columns:3.7em minmax(0,1fr);gap:10px;padding:8px 0;border-bottom:1px solid var(--line);font-size:15px;line-height:1.55}.pm li>b{font:700 17px/1.4 var(--hd);font-variant-numeric:tabular-nums;color:var(--acc)}.pm .mi li>b{color:var(--warn)}.pm strong{display:block;font-weight:700}
.wd{display:grid;grid-template-columns:9em minmax(0,1fr);gap:10px 16px;margin:18px 0 14px;font-size:15px;line-height:1.65}.wd dt{font-weight:700}.wd li+li{margin-top:3px}
.itb{font-size:14.5px}.itb th,.itb td{padding:6px 12px 6px 0}.itb thead th{vertical-align:bottom;line-height:1.35}.itb th{text-align:left}.itb thead th{text-align:right}.itb thead th.cg,.itb thead .cg+th{text-align:left}.itb tbody th{font-weight:600}.itb tbody tr:not(.fr)>*{border-top:0}.itb tr>*{border-bottom:0;border-top:1px solid var(--line)}.itb .fr>*{border-top:1px solid light-dark(#b9c1d0,#54607a)}.itb thead tr>*{border-top:0}.itb .cg{text-align:left;vertical-align:top;white-space:nowrap}.cg small{color:var(--mut);margin-left:7px}.itb .st,.itb .sm{color:var(--mut)}.itb .bd{white-space:normal;text-align:right;color:var(--mut);font-size:14px;line-height:1.45}.got{position:relative}.got i{display:inline-block;width:52px;height:7px;border-radius:4px;margin-right:10px;vertical-align:2px;background:linear-gradient(var(--no) 0 0) 0/var(--w) 100% no-repeat var(--trk)}.got b{display:inline-block;min-width:2.35em}.got small{display:inline-block;min-width:1.7em;text-align:left;color:var(--mut)}
@media(max-width:1000px){.e-it li{grid-template-columns:10.5em minmax(0,1fr)}.e-it li>span{grid-column:2}.e-it i{display:inline}.e-it i+i::before{content:" · "}}
@media(max-width:760px){.e-six li{grid-template-columns:4.2em minmax(0,1fr) auto;gap:6px 12px}.e-six .e-ln{grid-area:2/1/3/4}.e-six em{font-size:17px}.e-it li{grid-template-columns:minmax(0,1fr)}.e-it li>span{grid-column:1}.e-it b small{display:inline;margin-left:7px}.pm{grid-template-columns:minmax(0,1fr)}.wd{grid-template-columns:minmax(0,1fr);gap:2px}.wd dd{margin-bottom:10px}.why{margin-inline:-6px;padding-inline:14px}.itb{font-size:13.5px}.itb .st,.itb .cg,.got i{display:none}.itb th,.itb td{padding-right:8px;white-space:normal}.e-box th,.e-box td{padding:10px 8px;font-size:13.5px}.e-box thead td{width:5.6em}.e-box td b{font-size:25px}.e-heat{font-size:14px}.e-heat thead th{font-size:12px;letter-spacing:-.04em}.e-heat th:first-child{width:3.6em}.e-heat th small{display:block;margin:3px 0 0;font-size:11.5px}.e-sam .e-t{padding-left:10px;font-size:14px}}
/* 설명 끝 */
"""

def attach(path):
    """예전 설명을 지우고 새 설명을 넣는다"""
    h = path.read_text(encoding='utf-8'); A, Z = MARK
    h = re.sub(r'/\* 설명 시작 \*/.*?/\* 설명 끝 \*/\n', '', re.sub(re.escape(A) + '.*?' + re.escape(Z), '', h, flags=re.S), flags=re.S)
    def put(before, text, after=''):   # before 바로 뒤, after 바로 앞에 넣는다. 그런 자리가 하나가 아니면 멈춘다
        nonlocal h
        if h.count(before + after) != 1: sys.exit(f'{path.name}: 붙일 자리를 찾지 못했습니다 → {(before + after)[:60]!r}')
        h = h.replace(before + after, before + text + after)
    book = re.search(r'href="([^"]*투자가능점수_계산표\.xlsx)"', h)
    if not book: sys.exit(f'{path.name}: 엑셀 계산표 링크가 없습니다')
    put('', CSS, '</style>'); put('<nav aria-label="목차">', A + '<a href="#what">점수 설명</a>' + Z)
    put('', A + what(book[1]).rstrip('\n') + Z, '\n<section class="band" id="sum">'); put('</table></div>', A + items() + Z, '</section>\n<section class="band" id="lim">')
    put('항목별 점수가 펼쳐진다.', A + ' ‘점수 풀이’에는 왜 이 점수인지, 무엇부터 확인할지 적었다.' + Z, '</p>')
    for s in S:
        i = h.find(f'<details id="{s["code"]}"'); j = h.find('</aside>\n', i); k = h.find('</details>', i)
        if i < 0 or not i < j < k: sys.exit(f'{path.name}: {s["name"]} 자리를 찾지 못했습니다')
        h = h[:j + 9] + A + explain(s) + Z + h[j + 9:]
    path.write_text(h, encoding='utf-8'); return len(h.encode())

if __name__ == '__main__':
    for path in map(Path, sys.argv[1:] or [HERE / '투자가능점수_레포트.html', HERE.parent / 'web' / '37-page.html']):
        if not path.exists(): sys.exit(f'파일이 없습니다: {path}')
        print(f'{path.name}: {attach(path) / 1000:,.0f}KB')
