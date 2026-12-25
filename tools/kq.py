"""판매처 검색어 고르기 (build.py와 shops.py가 함께 씀)"""
import json, os, re
P=lambda *a: os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),*a)
GEN={'피규어','스케일','1/7','1/6','1/8','Ver.','ver.','2.0','3.0','완성품','넨도로이드','figma','[Basic]','Basic'}
try: SQ=json.load(open(P('data','search_ko.json')))
except Exception: SQ={}
def kq(x):
    if SQ.get(x['id']): return SQ[x['id']]
    hg=lambda t: re.search('[가-힣]',t or '')
    c=x.get('c') or ''
    if hg(c):
        w=[t for t in re.split(r'\s+',re.sub(r'\(.*?\)','',c)) if t and t not in GEN]
        if w and w[-1] not in ('미쿠','하츠네'): return w[-1]
    n=re.sub(r'\[.*?\]|\(.*?\)','',x['n'])
    head,_,tail=n.partition(':')
    w=[t.strip('~!') for t in head.split() if t.strip('~!') and t not in GEN]
    if w and w[-1] in ('미쿠','하츠네') and tail.strip():
        t=[v for v in tail.split() if v not in GEN]
        if t: return t[0]
    return w[-1] if w else x['n']


# ---- 화면의 판매처 검색 링크와 판매처 검색에 쓰는 말 ----
# 카페24 판매처 검색은 낱말마다 부분 일치라 "아카이브 마리"가 "블루아카이브 이오치마리"를 찾는다.
# 그래서 짧은 이름 하나로 찾지 않고 성·이름, 원작, 라인업을 함께 넣는다.
SER=[('블루 아카이브','아카이브'),('우마무스메','우마무스메'),('승리의 여신','니케'),('벽람항로','벽람'),('명일방주','명일방주'),('소녀전선','소녀전선'),('홀로라이브','홀로라이브'),
     ('Fate','페이트'),('에반게리온','에반게리온'),('비스크 돌','비스크'),('러브라이브','러브라이브'),('니디','니디'),('유니콘','유니콘'),('오버로드','오버로드'),('늑대와','늑대와'),('제로부터','제로'),('원신','원신'),
     ('명조','명조'),('스타레일','스타레일'),('니디','니디'),('장송','프리렌'),('약사의','약사'),('도묘필기','도묘'),('니어','니어'),('카드캡터','카드캡터'),('봇치','봇치'),
     ('프로젝트 세카이','세카이'),('메이드 인','어비스'),('최애','최애'),('걸즈 밴드','걸즈'),('마도카','마도카'),('주술','주술'),('귀멸','귀멸'),('별의 커비','커비'),('단간론파','단간론파'),('팔스랜더','팔스')]
try: QF=json.load(open(P('data','search_q.json')))
except Exception: QF={}
def query(x,wn=''):
    if QF.get(x['id']): return QF[x['id']]
    n=x.get('n0') or x['n']
    n=re.sub(r'\[.*?\]|\(.*?\)|G\.S\. Collection|SSR FIGURE|1/\d+|스케일|피규어',' ',n)
    head,_,tail=n.partition(':')
    skip=GEN|{'Collection','프라모','대형','&','x','the','The','feat.','feat','of'}
    tok=lambda s:[t.strip('~!"*,') for t in re.split(r'[\s/&*]+',s) if t.strip('~!"*,') and t not in skip and not t.lower().startswith('ver')]
    h,tl=tok(head),tok(tail)
    if h[:1]==['하츠네'] or '미쿠' in h:
        ex=[t for t in h if t not in ('하츠네','미쿠')]+tl
        q=['미쿠']+ex[:1]
    elif len(h)>=2 and re.search('[가-힣]',h[0]): q=h[:2]
    else:
        q=h[:1] or [kq(x)]
        if len(q[0])<=3 and x['t']!='nendo':
            s=next((b for a,b in SER if a in wn),'')
            if s and s not in q[0]: q=[s]+q
    if x['t']=='nendo': q=['넨도로이드']+q
    return ' '.join(q)
