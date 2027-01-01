"""data/*.json 으로 사이트 파일(index.html, p/*.html, w/*.html, m/*.html, c/*.html, k/*.html, sitemap.xml, robots.txt, privacy.html, about.html)을 만든다.
curated(검수된 데이터)가 우선이고, collected(자동 수집)는 curated에 없는 상품만 '원문 정보'로 붙는다."""
import bisect, json, html, re, hashlib, os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P=lambda *a: os.path.join(ROOT,*a)
cfg=json.load(open(P('data','site.json')))
W=json.load(open(P('data','works.json')))
D=json.load(open(P('data','products.json')))
COL=json.load(open(P('data','collected.json'))) if os.path.exists(P('data','collected.json')) else {"items":{}}
import statistics, datetime as _dt
PM=json.load(open(P('data','price_model.json')))
TODAY=(_dt.datetime.now(_dt.timezone.utc)+_dt.timedelta(hours=9)).date()   # 한국 날짜
ADS=bool(cfg.get('ads'))
e=html.escape
known={x.get('u','').rstrip('/') for x in D}
KO=json.load(open(P('data','ko.json'))) if os.path.exists(P('data','ko.json')) else {}
SK=json.load(open(P('data','series_ko.json'))) if os.path.exists(P('data','series_ko.json')) else {}
RL=json.load(open(P('data','releases.json'))) if os.path.exists(P('data','releases.json')) else {}
MAXG=6   # 상품당 보여 줄 공식 사진 수: 대표 1장 + 전체 목록에서 고르게 고른 5장(앞·옆·뒤·세부를 구별할 수 있는 최소한)
def pick_photos(imgs,main=''):
    a=list(dict.fromkeys(imgs))
    if len(a)<=MAXG: return a
    keep=[a[round(i*(len(a)-1)/(MAXG-1))] for i in range(MAXG)]
    if main in a and main not in keep: keep[0]=main
    return keep
byurl={it.get('url','').rstrip('/'):it for it in COL['items'].values() if it.get('url')}
try: MO=json.load(open(P('data','months.json')))
except Exception: MO={'months':{},'items':{}}
MOF={}
for _m,_ids in [*MO['months'].items(),*MO.get('partial',{}).items()]:
    for _i in _ids: MOF.setdefault(_i,[]).append(_m)
try: JA=json.load(open(P('data','reissue.json')))['items']   # 일본어 공식 목록: 최근 발매월 m, 몇 번째 재판인지 n, 예전 달 h
except Exception: JA={}
_cal=sorted((int(i),v['m']) for i,v in JA.items() if not v.get('n'))   # 재판이 없는 상품의 번호와 발매월
def first_ok(pid,m,lim=18):
    """상품 페이지의 가장 이른 달이 정말 첫 발매인지: 번호가 비슷한 상품들보다 1년 반 넘게 늦으면 예전 재판의 달로 본다"""
    if not _cal: return False
    i=bisect.bisect(_cal,(int(pid),'')); near=sorted(v for _,v in _cal[max(0,i-20):i+20]); y,k=map(int,near[len(near)//2].split('-'))
    return int(m[:4])*12+int(m[5:7])<=y*12+k+lim
def rel_of(pid,page,name=''):
    """공식 월별 목록의 달을 최근 발매월로 쓰고, 상품 페이지에 남은 그 이전 달을 지난 발매로 붙인다.
    종류: 최초, 재판, 일반 예약분, 이전 발매(첫 발매인지 확인되지 않은 옛 발매)"""
    base=[list(r) for r in (page or RL.get(pid) or [])]
    ja=JA.get(pid); ms=MOF.get(pid,[])+([ja['m']] if ja else [])
    if not ms:
        o=[list(r) for r in (RL.get(pid) or page or [])]
        if len(o)>1 and 'rerelease' in name.lower(): o[-1][1]='재판'
        return o
    cur=max(ms); n=ja.get('n',0) if ja else 0; kind={r[0]:r[1] for r in base}
    re_=bool(n) or bool(re.search('rerelease|renewal',name,re.I))  # 리뉴얼 패키지판도 다시 낸 상품이다
    re_=re_ or (not ja and bool(MO['items'].get(pid,{}).get('re')))
    old=sorted({r[0] for r in base if r[0]<cur}|{m for m in (ja or {}).get('h',[]) if m<cur})
    more='일반 예약분' if 'preorder' in name.lower() else '추가 발매'   # 재판 표시 없이 나뉘어 나온 물량(행사 선행 뒤 온라인 예약분 등)
    if not re_: return [[m,kind.get(m) or '최초'] for m in old]+[[cur,more if old else '최초' if not ja or first_ok(pid,cur,60) else '공식 표기 발매월']]   # 번호보다 5년 넘게 늦으면 첫 발매로 단정하지 않는다
    out=[]
    for i,m in enumerate(old):
        if i==0: k='최초' if len(old)>=max(n,1) or first_ok(pid,m) else '이전 발매'
        else: k='재판' if len(old)<=max(n,1) else more   # 재판 횟수보다 달이 많으면 나눠 보낸 물량
        out.append([m,k])
    return out+[[cur,'재판']]
def count_re(x,pid):
    """재판 기록: rn=몇 번째 재판까지 나왔는지(0=공식 목록에 재판 표시 없음). 공식 목록에 없거나, 목록에 재판 표시가 거의 없던 2023년 이전 상품은 적지 않는다"""
    if pid in JA and (JA[pid].get('n') or len(x['r'])==1 and x['r'][0][1]=='최초' and x['r'][0][0]>='2024'): x['rn']=JA[pid].get('n',0)
for x in D:   # 검수 상품에도 공식 사진 목록을 붙인다
    it=byurl.get(x.get('u','').rstrip('/'))
    if it and it.get('images'): x['g']=pick_photos(it['images'],x.get('img',''))
    _p=re.search(r'/product/(\d+)',x.get('u',''))
    if _p and (MOF.get(_p[1]) or _p[1] in JA):
        x['r']=rel_of(_p[1],(it or {}).get('releases') or x.get('r'),x.get('o','')); count_re(x,_p[1])
    if it:
        for f,g in (('h','height'),('sc','sculptor'),('pt','paint'),('dl','deadline'),('y','price')):
            if not x.get(f) and it.get(g): x[f]=it[g]
try: SHIP=json.load(open(P('data','ship.json')))['items']   # 공식 출하 일정표의 날짜
except Exception: SHIP={}
def slug(t): return 's-'+hashlib.md5(t.encode()).hexdigest()[:8]
def mkslug(raw): return re.sub(r'[^a-z0-9]+','-',raw.lower()).strip('-') or 'k-'+hashlib.md5(raw.encode()).hexdigest()[:8]
def color(t): h=int(hashlib.md5(t.encode()).hexdigest()[:6],16); return '#%02x%02x%02x'%(60+h%120,60+(h>>8)%120,60+(h>>16)%120)
PENDING={}
for pid,it in sorted(COL['items'].items()):
    if not it.get('ok') or it.get('url','').rstrip('/') in known: continue
    if re.search(r'figmaplus|parts set|base parts|option parts|face plate|joint set|rubber mascot|rubber charm|nendoroid plus:',it['name'],re.I): continue
    ko=KO.get(pid,{})
    if ko.get('ex'): continue
    if not ko.get('n'):
        PENDING[pid]={'name':it['name'],'series':it.get('series'),'type':it['type']}; continue   # 번역 전 상품은 사이트에 올리지 않음
    ser=it.get('series') or ''
    sk=SK.get(ser,{})
    k=sk.get('key') or slug(ser)
    if k=='voca' and '미쿠' in ko.get('c',''): k='miku'   # 여러 캐릭터 시리즈로 나온 미쿠 상품
    W.setdefault(k,{'n':sk.get('n',ser),'s':'원작','c':color(ser),'k':ser})
    x={'id':'g'+pid,'w':k,'n':ko.get('n',it['name']),'o':it['name'],'c':ko.get('c',it.get('character','')),'mk':it.get('maker') or 'Good Smile Company',
       't':it['type'],'ln':it.get('line',''),'y':it.get('price') or 0,'r':rel_of(pid,it.get('releases'),it['name']),'u':it['url'],'k':'','raw':True}
    for a,b in (('img','image'),('h','height'),('sc','sculptor'),('pt','paint')):
        if it.get(b): x[a]=it[b]
    if it.get('tax'): x['tx']=it['tax']
    if it.get('deadline'): x['dl']=it['deadline']
    if it.get('images'): x['g']=pick_photos(it['images'],it.get('image',''))
    count_re(x,pid); D.append(x)

# 굿스마일 밖의 상품: 공식 사진이 있는 것만 직접 확인해 적은 목록. 사진 사용을 막은 제조사(코토부키야·후류·프라임1 스튜디오·알터·애니플렉스 온라인몰)의 상품은 싣지 않는다
for _f in ('manual_photo.json',):
    if not os.path.exists(P('data',_f)): continue
    for it in json.load(open(P('data',_f))):
        if it['u'].rstrip('/') in known: continue
        ser=it.pop('series'); sk=SK.get(ser,{}); nm=sk.get('n',ser)
        k=sk.get('key') or next((a for a,b in W.items() if b['n']==nm),None) or slug(ser)
        W.setdefault(k,{'n':nm,'s':'원작','c':color(ser),'k':ser})
        D.append({'t':'scale','k':'','raw':True,**it,'w':k})

# 사진이 없는 상품은 싣지 않는다
_np=[x['id'] for x in D if not x.get('img')]
if _np: print('사진이 없어 뺀 상품:',len(_np),_np[:20])
D=[x for x in D if x.get('img')]

json.dump(PENDING,open(P('data','pending_ko.json'),'w'),ensure_ascii=False,indent=1)
if PENDING: print('번역 대기(사이트 미게시):',len(PENDING))
MKKO={'ORANGE ROUGE':'오랑주 루즈','SEGA':'세가','Sentinel':'센티넬','Kyoto Figure':'교토 피규어','Bandai Namco Filmworks':'반다이남코 필름웍스','GOODSMILE RACING':'굿스마일 레이싱','PONY CANYON':'포니캐년','ENSOUTOYS':'엔소토이즈','ABC ANIMATION':'ABC 애니메이션','Phat! Company':'팻 컴퍼니','グッドスマイルアーツ上海':'굿스마일 아츠 상하이','マックスファクトリー':'맥스팩토리','Myethos':'미토스','UNION CREATIVE':'유니온 크리에이티브','KOTOBUKIYA':'코토부키야','PRIME 1 STUDIO':'프라임1 스튜디오','FuRyu':'후류','KADOKAWA':'카도카와','Aniplex':'애니플렉스','MegaHouse':'메가하우스','SQUARE ENIX':'스퀘어 에닉스','Wonderful Works':'원더풀 웍스','Sushing':'수싱','Phat!':'팻 컴퍼니','Good Smile Company':'굿스마일컴퍼니','Max Factory':'맥스팩토리','Good Smile Arts Shanghai':'굿스마일 아츠 상하이','Good Smile Arts':'굿스마일 아츠','Claynel':'클레이넬',
 'DMM Factory':'DMM 팩토리','MEIFA (Solarain)':'솔라레인','Infinity Studio':'인피니티 스튜디오','Miyuki':'미유키','KLOCKWORX':'클락웍스','Luminous Box':'루미너스 박스','WAVE':'웨이브','WING':'윙','Yostar Shop':'요스타 샵','INTELLIGENT SYSTEMS':'인텔리전트 시스템즈'}
def tidy(x):
    x['mk']=MKKO.get(x.get('mk'),x.get('mk') or '제조사 미확인')
    ln=x.get('ln') or ''
    ln=re.sub(r'(?i)^nendoroid','넨도로이드',ln); ln=re.sub(r'(?i)(1/\d+(?:\.\d+)?)\s*scale',r'\1 스케일',ln); ln=re.sub(r'(?i)^scale figure$','스케일 피규어',ln)
    x['ln']=ln
    m=re.search(r'1/\d+(?:\.\d+)?',ln+' '+(x.get('o') or ''))
    if m: x['sl']=m.group(0)+' 스케일'
    elif x['t']=='nendo': x['sl']='논스케일'
    elif x['t']=='figma': x['sl']='논스케일 가동'
    else: x['sl']='비율 미표기'
    if x['t']=='scale' and '스케일' not in x['n'] and not x.get('n0'):
        x['n0']=x['n']; x['n']=f"{x['n']} {x['sl'] if x['sl']!='비율 미표기' else ''} 피규어".replace('  ',' ')
    x['mks']={'굿스마일컴퍼니':'굿스마일','굿스마일 아츠 상하이':'굿스마일 상하이','굿스마일 아츠':'굿스마일 아츠'}.get(x['mk'],x['mk'])
    return x
D=[tidy(x) for x in D]
# ---- 캐릭터별(c/)·제조사별(k/) 묶음. 이름 정리 규칙은 data/chars.json ----
CH=json.load(open(P('data','chars.json')))
_grp={o:m for m,v in CH['works'].items() for o in v}
def cgroup(x): n=W[x['w']]['n']; return _grp.get(n,n)   # 같은 캐릭터로 볼 원작 묶음. 묶음이 다르면 이름이 같아도 섞지 않는다
for x in D:
    new=CH['spell'].get(cgroup(x),{}).get(x.get('c'))
    if new: x['k']=(x.get('k','')+' '+x['c']).strip(); x['c']=new   # 예전 표기로도 검색되게 남긴다
def charsof(x):
    a=CH['also'].get(cgroup(x),{}); o=[]
    for c in (x.get('c') or '').split(' · '):
        c=next((k for k,v in a.items() if k!=c and c in v and k in x['n']),c)   # 캐릭터는 '하츠네 미쿠', 상품 이름은 '레이싱 미쿠'인 경우
        o+=a.get(c,[c])
    return [c for c in dict.fromkeys(o) if c and c not in CH['skip']]
# 권리자 요청 처리: data/hide.json 에 적은 상품·제조사는 사진이나 페이지 전체를 내린다
HD=json.load(open(P('data','hide.json'))) if os.path.exists(P('data','hide.json')) else {}
D=[x for x in D if x['id'] not in HD.get('items',[])]
for x in D:
    if HD.get('all_photos') or x['id'] in HD.get('photos',[]) or x['mk'] in HD.get('maker_photos',[]):
        x.pop('img',None); x.pop('g',None)
MINC=2   # 상품이 이보다 적은 캐릭터·제조사는 페이지를 만들지 않는다
BC,BK={},{}
for x in D:
    for c in charsof(x): BC.setdefault((cgroup(x),c),[]).append(x)
    if x['mk']!='제조사 미확인': BK.setdefault(x['mk'],[]).append(x)
BC={k:v for k,v in BC.items() if len(v)>=MINC}; BK={k:v for k,v in BK.items() if len(v)>=MINC}
CS={k:'c-'+hashlib.md5('|'.join(k).encode()).hexdigest()[:8] for k in BC}
_raw={}
for a,b in sorted(MKKO.items(),key=lambda v:not v[0].isascii()): _raw.setdefault(b,a)   # 주소는 영어 이름으로
KS={m:mkslug(_raw.get(m,m)) for m in BK}
assert len(set(CS.values()))==len(CS) and len(set(KS.values()))==len(KS),'캐릭터·제조사 주소가 겹침'
for x in D:
    cp=[[CS[k],k[1]] for c in charsof(x) if (k:=(cgroup(x),c)) in CS]
    if cp: x['cp']=cp
# 사람이 볼 것: 다른 원작에 같은 이름이 있거나, 한 묶음 안에 순서만 다르거나 한 글자만 다른 이름
_all={(cgroup(x),c) for x in D for c in charsof(x)}; _by={}
for g_,c in _all: _by.setdefault(c,set()).add(g_)
_dup=sorted((c,sorted(v)) for c,v in _by.items() if len(v)>1)
if _dup: print('이름은 같고 원작이 달라 나눈 캐릭터:',_dup)
_near=sorted((g_,a,b) for g_,a in _all for h_,b in _all if g_==h_ and a<b and len(a)>3 and (sorted(a.split())==sorted(b.split()) or len(a)==len(b) and sum(p!=q for p,q in zip(a,b))==1))
if _near: print('같은 캐릭터인지 확인할 이름(같으면 chars.json 의 spell 에 추가):',_near)
# 예약 마감일 정리: 2100년은 '정해지지 않음' 표시값, 재판 상품에 남은 옛 마감일은 첫 판매 때 것이라 뺀다. 2000년대 초의 자리 채움 값과 발매월보다 늦은 마감일도 실제 날짜가 아니다
for x in D:
    if x.get('dl') and (x['dl']>='2099' or x['dl']<'2006' or (x.get('r') and x['dl'][:7]>max(r[0] for r in x['r'])) or ('(재판)' in x['n'] and x['dl']<TODAY.isoformat())): x.pop('dl')
# 같은 이름이 둘 이상이면 제조사를 붙여 구별
import collections
_c=collections.Counter(x['n'] for x in D)
for x in D:
    if _c[x['n']]>1: x['n']+=f" ({x['mks']})"
from kq import query
PRDAYS=21   # 판매처 가격은 확인한 지 이 날수가 지나면 보여 주지 않는다
SOKNOWN=('매니아하우스','히어로타임','호비랜드푸치')   # 검색 결과에 품절 표시를 하는 판매처. 나머지는 재고를 알 수 없다고 적는다
try: SL=json.load(open(P('data','shoplinks.json')))
except Exception: SL={}
try: DEAD=set(json.load(open(P('data','linkcheck.json'))).get('dead',[]))
except Exception: DEAD=set()
for x in D:
    x['q']=query(x,W[x['w']]['n'])
    lk={n:v for n,v in SL.get(x['id'],{}).items() if not n.startswith('_') and v['u'] not in DEAD}
    if lk: x['lk']={n:v['u'] for n,v in lk.items()}
    # 판매처 가격: 판매처 → [판매가, 상태(0 판매 중, 1 품절, 2 재고 표시 없음), 확인한 날, 특전 표기 여부]
    x['_pr']={n:[v['p'],1 if v.get('so') else 0 if n in SOKNOWN else 2,v['pt'],int('특전' in v['n'])] for n,v in lk.items()
              if v.get('p') and (TODAY-_dt.date.fromisoformat(v['pt'])).days<=PRDAYS}
    am=[]
    for n,v in lk.items():   # 판매처 상품명에 적힌 국내 입고 시기
        m=re.search(r'\[(\d\d)년\s*(\d{1,2})월\s*입하\]',v['n']); m2=re.search(r'\((\d{1,2})월\s*입고\s*예정\)',v['n'])
        if m: am.append((f"20{m[1]}-{int(m[2]):02d}",n))
        elif m2 and v.get('t'):   # 연도 없이 달만 적은 곳: 확인한 날에서 가장 가까운 해
            y0,m0=int(v['t'][:4]),int(v['t'][5:7]); g=int(m2[1])-m0
            am.append((f"{y0+(1 if g<-6 else -1 if g>6 else 0)}-{int(m2[1]):02d}",n))
        elif re.search('입고완료',v['n']): x.setdefault('ar',f'입고 완료 ({n} 표기)')
    if x['r']: am=[a for a in am if a[0]>=x['r'][-1][0]]   # 제조사 발매보다 이른 입고월은 연기 전이나 지난 물량의 표기이므로 쓰지 않는다
    if am: x['am']=list(min(am)); x['ar']=f"{x['am'][0][:4]}년 {int(x['am'][0][5:])}월 ({x['am'][1]} 표기)"
    pn=re.search(r'/product/(\d+)',x.get('u',''))
    if pn and SHIP.get(pn[1]): x['sd']=SHIP[pn[1]]
# 예측가 배수: 판매처에서 읽은 가격이 종류별로 10건 이상이면 그 중앙값을, 아니면 price_model.json의 표본을 쓴다
for _k,_v in PM['samples'].items():
    _b=statistics.median(_v)
    _s=[round(p[0]/x['y'],2) for x in D if x['t']==_k and x.get('y') for p in x['_pr'].values() if .5<p[0]/x['y']/_b<2]
    if len(_s)>=10:
        PM['samples'][_k]=_s; PM['checked']=max([PM['checked']]+[p[2] for x in D if x['t']==_k for p in x['_pr'].values()])
MUL={k:round(statistics.median(v),2) for k,v in PM['samples'].items()}
_odd=[]
for x in D:   # 정가로 본 값의 절반보다 싸거나 두 배보다 비싸면 다른 상품이나 예약금일 수 있어 쓰지 않는다
    pr=x.pop('_pr')
    if x.get('y'):
        for n in [n for n,p in pr.items() if not .5<p[0]/(x['y']*MUL[x['t']])<2]: _odd.append((x['id'],n,pr.pop(n)[0],round(x['y']*MUL[x['t']]))); x['lk'].pop(n)   # 다른 상품일 가능성이 커서 연결도 뺀다
        if 'lk' in x and not x['lk']: x.pop('lk')
    if pr: x['pr']=pr
if _odd: print('정가와 크게 달라 뺀 판매처 가격:',len(_odd),_odd[:20])
print('판매처 가격이 있는 상품:',sum(1 for x in D if x.get('pr')),'· 두 곳 이상:',sum(1 for x in D if len(x.get('pr',{}))>1))
# 얼굴 위치와 외형 태그 (data/looks.json). 대표 사진이 바뀌면 좌표가 맞지 않으므로 사진 주소 끝자리가 같을 때만 쓴다
try: LK=json.load(open(P('data','looks.json')))
except Exception: LK={}
for x in D:   # 얼굴 없이 몸만 크게 찍은 사진은 갤러리에서 뺀다 (looks.json 의 xp)
    _xp=LK.get(x['id'],{}).get('xp')
    if _xp and x.get('g'): x['g']=[u for u in x['g'] if u[-16:] not in _xp]
def mainpic(x):
    g=x.get('g') or []
    return g[0] if g and x['img'] not in g and not x.get('fp') else x['img']
# 예전 표기로 적힌 값이 들어와도 화면의 말은 하나로 고정한다
LKOLD={'짧은 머리':'숏컷','어깨 길이':'중단발','긴 머리':'장발','트윈테일':'양갈래','모자·관':'모자','무대·아이돌':'무대의상','동양풍 의상':'전통의상','판타지 의상':'판타지의상','갑옷·전투복':'전투복','스포츠·레이싱':'운동복','서 있음':'서기','앉음':'앉기','누움':'눕기','역동적':'움직이기','SD(넨도로이드)':'SD형','보통 체형':'보통형','아담한 체형':'아담형','장신 체형':'장신형','건장한 체형':'근육형'}
LKITEM=('안경','모자','무기','총기','악기')
for o in LK.values():
    for k in ('len','fit','pose','body'):
        if o.get(k): o[k]=LKOLD.get(o[k],o[k])
    if isinstance(o.get('sty'),str): o['sty']=[o['sty']]
    for k in ('sty','ft'):
        if o.get(k): o[k]=[LKOLD.get(v,v) for v in o[k]]
    o['it']=[v for v in o.get('ft',[]) if v in LKITEM]; o['ft']=[v for v in o.get('ft',[]) if v not in LKITEM]
_hair={}
for x in D:
    o=LK.get(x['id'])
    if o and o.get('hair') and x.get('c') and not o.get('n'): _hair.setdefault(x['c'],[]).append(tuple(o['hair']))
NOLOOK=[]
for x in D:
    o=LK.get(x['id'])
    if o:
        x['a']={k:o[s] for k,s in (('h','hair'),('m','face'),('l','len'),('s','sty'),('o','fit'),('c','col'),('f','ft'),('i','it'),('p','pose'),('b','body')) if o.get(s)}
        if x.get('img') and mainpic(x).endswith(o['im']) and o.get('f'): x['fc']=o['f']
        if o.get('v')=='전체': x['vf']=1
        if o.get('p') and 'fc' in x:   # 얼굴이 크게 찍힌 사진. 갤러리에서 사라졌으면 쓰지 않는다
            u=next((u for u in x.get('g') or [] if u.endswith(o['p'][0])),None)
            if u: x['pf']=[u]+o['p'][1:]
    else:   # 새 상품: 같은 캐릭터의 머리색과 넨도로이드 체형만 채워 두고, 나머지는 판독 전으로 남긴다
        a={}
        if _hair.get(x.get('c')): a['h']=list(collections.Counter(_hair[x['c']]).most_common(1)[0][0])
        if x['t']=='nendo': a['b']='SD형'
        if a: x['a']=a
    if not o or (x['t']=='scale' and x.get('img') and 'fc' not in x): NOLOOK.append(x['id'])
if NOLOOK: print('외형·얼굴 위치 미기록:',len(NOLOOK),NOLOOK[:20])
def face(x,k=2.3,alt='',lazy=True):
    """얼굴 둘레(상반신)만 보이는 정사각 사진 틀. templates/index.html 의 fcx 와 같은 계산"""
    at=f'src="{e(mainpic(x))}" alt="{e(alt)}" referrerpolicy="no-referrer"'+(' loading="lazy"' if lazy else '')
    if x['t']!='scale' or x.get('vf'):   # 넨도로이드·figma는 전신
        return f'<span class="nfw">'+''.join(f'<i class="{c}" aria-hidden="true"><img src="{e(mainpic(x))}" alt="" referrerpolicy="no-referrer"></i>' for c in ('nb','nb r'))+f"""<img class="nf" {at} onload="this.parentNode.classList.toggle('w',this.naturalWidth/this.naturalHeight>this.parentNode.clientWidth/this.parentNode.clientHeight)"></span>"""
    if 'fc' not in x: return f'<img class="ph" {at}>'
    pf=x.get('pf'); fx,fy,s,*z=pf[1:] if pf else x['fc']; h=min(1,z[0] if z else max(.4 if k>2.5 else .17,s*k))
    if pf: at=at.replace(e(mainpic(x)),e(pf[0]))
    X=min(1-h,max(0,fx-h/2)); Y=min(1-h,fy-h*.45)
    top=f'{-Y/h*100:.3f}%' if Y>=0 else f'calc(max({Y:.3f},-1*var(--m,0))*{-100/h:.3f}%)'
    ex=f'style="object-position:{e(x["fp"])}"' if x.get('fp') and not pf else '''onload="this.parentNode.style.setProperty('--m',Math.max(0,.18*(this.naturalHeight/this.naturalWidth-1)).toFixed(3))"'''
    return f'<span class="fcw" style="width:{100/h:.3f}%;height:{100/h:.3f}%;left:{-X/h*100:.3f}%;top:{top}"><img {at} {ex}></span>'
def looktext(x):
    a=x.get('a') or {}
    return [v if v=='금발' else v+' 머리' for v in a.get('h',[])]+[a[k] for k in ('m','l') if a.get(k)]+a.get('s',[])+[a[k] for k in ('o',) if a.get(k)]+[v+' 의상' for v in a.get('c',[])]+a.get('f',[])+a.get('i',[])+[a[k] for k in ('p','b') if a.get(k)]
def alike(x):
    A=x.get('a') or {}
    if not A: return []
    sh=lambda p,q,k: len(set(p.get(k,[]))&set(q.get(k,[])))
    eq=lambda q,k,n: n if A.get(k) and A.get(k)==q.get(k) else 0
    r=[]
    for y in D:
        B=y.get('a')
        if not B or y['id']==x['id'] or y['w']==x['w']: continue   # 같은 원작은 따로 보여 주므로 뺀다
        s=(3 if sh(A,B,'h') else 0)+eq(B,'l',1)+eq(B,'m',1)+(2 if set(A.get('s',[]))&set(B.get('s',[]))-{'생머리'} else 0)+eq(B,'o',3)+(2 if sh(A,B,'c') else 0)+min(4,2*(sh(A,B,'f')+sh(A,B,'i')))+eq(B,'p',.5)+eq(B,'b',.5)+(1 if x['t']==y['t'] else 0)
        if s>=8: r.append((-s,y['id'],y))
    return [y for _,_,y in sorted(r,key=lambda v:v[:2])[:8]]
HN='''<nav class="hn" aria-label="바로가기"><a href="../w/index.html">원작별</a><a href="../c/index.html">캐릭터별</a><a href="../k/index.html">제조사별</a><a href="../m/index.html">월별 발매</a><a href="../stats/index.html">통계</a></nav><form class="hs" role="search" onsubmit="location.href='../index.html#q='+encodeURIComponent(this.q.value.trim());return false"><input name="q" type="search" required placeholder="피규어, 원작 이름 검색" aria-label="피규어 검색"><button>검색</button></form>'''
def crumbs(*a):
    """검색 결과에 '피규어리 > 원작 > 상품' 경로가 보이게 하는 표시. a: (이름, 사이트 안 주소)"""
    return '<script type="application/ld+json">'+json.dumps({'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':i+1,'name':n,'item':f"{cfg['base']}/{u}"} for i,(n,u) in enumerate((('피규어리',''),)+a)]},ensure_ascii=False,separators=(',',':')).replace('</','<\\/')+'</script>'
def og(title,desc,path,img=''):
    return f'<meta property="og:type" content="website"><meta property="og:site_name" content="피규어리"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{cfg["base"]}/{path}"><meta property="og:image" content="{e(img or cfg["base"]+"/assets/og.png?v=3")}"><meta name="twitter:card" content="summary_large_image">'
t=open(P('templates','index.html')).read()
j=lambda o: json.dumps(o,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
t=t.replace('{BASE}',cfg['base'])
LOGO=open(P('templates','logo.svg')).read().strip()
t=t.replace('{LOGO}',LOGO)
# 원작 줄임말(data/alias.json, 원작 한국어 이름 → 띄어 적은 줄임말)을 검색용 이름 k 에 붙인다
AL=json.load(open(P('data','alias.json'))); _wn={v['n']:v for v in W.values()}
for n,a in AL.items():
    if n in _wn: _wn[n]['k']=(_wn[n].get('k','')+' '+a).strip()
if set(AL)-set(_wn): print('줄임말의 원작을 찾지 못함:',sorted(set(AL)-set(_wn)))
t=t.replace('/*KS*/{}',j(KS)).replace('/*MUL*/{}',j(MUL)).replace('/*W*/{}',j(W)).replace('/*D*/[]',j(D))
t=t.replace('<!--AD:top-->',' <div class="adb top">광고</div>' if ADS else '').replace('<!--AD:mid-->','<div class="wrap"><div class="adb" style="margin-top:22px">광고</div></div>' if ADS else '')
t=t.replace("/*MAIL_U*/''",j(cfg.get('contact_user',''))).replace("/*MAIL_H*/''",j(cfg.get('contact_host','')))
shops=re.findall(r"\['([^']+)','(https?://[^']+)','([^']+)','([^']*)'\]",t)
def retext(x):
    """재판 기록 한 줄. templates/index.html 의 reTx 와 같은 말을 쓴다"""
    n,r=x.get('rn'),x['r']
    if not r: return ''
    if n is None: return '재판 상품 (몇 번째인지는 공식 표기 없음)' if '재판' in r[-1][1] else ''
    if not n: return '재판 기록 없음 (굿스마일 공식 목록 기준)'
    m=r[-1][0]; up=m>=TODAY.isoformat()[:7] and not any(d[:7]==m and d<=TODAY.isoformat() for d in x.get('sd',[]))   # 화면의 isUp 과 같은 기준
    t=(f'{fmk(r[-1][0])} 발매분이 ' if up else '')+(f'{n}번째 재판' if n>1 else '첫 재판')+('입니다' if up else f'까지 나왔습니다' if n>1 else '이 나왔습니다')
    if len(r)==n+1:   # 모든 발매월을 아는 상품만 간격을 적는다
        g=(int(r[-1][0][:4])-int(r[-2][0][:4]))*12+int(r[-1][0][5:])-int(r[-2][0][5:])
        t+=f". 직전 발매와의 간격은 {' '.join(v for v in (f'{g//12}년' if g>=12 else '',f'{g%12}개월' if g%12 else '') if v)}입니다"
    elif len(r)<n+1: t+='. 일부 발매월은 확인되지 않았습니다'
    return t+'.'
def won(x): return f"약 {round(x['y']*MUL[x['t']]/1000)*1000:,}원"
def lowest(x):
    """품절이 아닌 판매처의 가장 낮은 가격과 그 판매처들. templates/index.html 의 lowOf 와 같은 계산"""
    v={n:p for n,p in x.get('pr',{}).items() if p[1]!=1}
    if not v: return None
    m=min(p[0] for p in v.values())
    return m,[n for n,p in v.items() if p[0]==m],max(p[2] for p in v.values())
def pricelist(x,links):
    """판매처별 가격 목록. links: 판매처 → 상품 페이지 주소"""
    pr=x.get('pr',{}); lo=lowest(x)
    v=sorted(links,key=lambda n:(n not in pr,pr.get(n,[0,0])[1]==1,pr.get(n,[0])[0]))
    r=[]
    for n in v:
        p=pr.get(n)
        st=['판매 중','품절','재고는 판매처에서 확인'][p[1]] if p else '가격은 판매처에서 확인'
        if p and p[3]: st+=' · 특전 표기 있음'
        best=lo and p and p[1]!=1 and p[0]==lo[0] and len([1 for q in pr.values() if q[1]!=1])>1 and len({q[0] for q in pr.values() if q[1]!=1})>1
        r.append(f'<li><a href="{e(links[n])}" rel="noopener" target="_blank"{" class=so" if p and p[1]==1 else ""}><span>{e(n)}<small>{e(st)}</small></span><b>{"<em>최저</em>" if best else ""}{f"{p[0]:,}원" if p else "보러 가기"}</b></a></li>')
    a=[p[0] for p in pr.values() if p[1]!=1]
    note='' if len(a)<2 else '살 수 있는 판매처의 가격이 모두 같습니다. ' if len(set(a))==1 else f'판매처에 따라 {max(a)-min(a):,}원 차이가 납니다. '
    day=f"{md(max(p[2] for p in pr.values()))}까지 확인한 가격이며 " if pr else ''
    return f'<ul class="prl">{"".join(r)}</ul>'+(f'<p class="f">{note}{day}배송비, 적립금, 쿠폰은 넣지 않았습니다. 구매 전 판매처에서 다시 확인하세요.</p>' if pr else '')
def md(d): return f"{int(d[5:7])}월 {int(d[8:10])}일"
def fmk(v): y,m=v.split('-'); return f"{y}년 {int(m)}월"
def jo(w,a,b_):   # 받침에 맞는 조사
    ch=re.sub(r'[^0-9A-Za-z가-힣]','',w)[-1:] or '가'
    if '가'<=ch<='힣': k=(ord(ch)-0xAC00)%28
    elif ch.isdigit(): k={'0':21,'1':8,'3':16,'6':1,'7':8,'8':8}.get(ch,0)
    else: k=8 if ch.lower() in 'lr' else (16 if ch.lower() in 'mn' else 0)
    return w+((a if k and not (a=='으로' and k==8) else b_))
import urllib.parse as UP
CAFE24=('comics-art.co.kr','maniahouse.co.kr','herotime.co.kr','figurepresso.com','hobbylandpuch.com','oraora.kr')
NOPE=('메가하우스 공식몰','반다이남코몰 코리아','오라오라피규어')   # 자사 상품만 팔거나 검색해도 이 사이트의 상품이 나오지 않는 곳: 상품에는 걸지 않는다
def sbase(home):
    h=UP.urlparse(home).netloc.replace('www.','')
    if h in CAFE24: return home.rstrip('/')+'/product/search.html?keyword='
    if h in ('brand.naver.com','smartstore.naver.com'): return home.rstrip('/')+'/search?q='
t=t.replace('/*SHOPQ*/{}',j({n:sbase(u) for n,u,_,_ in shops if sbase(u)})).replace('/*NOPE*/[]',j(NOPE))
open(P('index.html'),'w').write(t)
def shop_link(home,x,name=''):
    if x.get('lk',{}).get(name): return x['lk'][name],'page'
    s=sbase(home)
    return (s+UP.quote(x['q']),'search') if s else (home,'home')
os.makedirs(P('p'),exist_ok=True)
for f in os.listdir(P('p')): os.remove(P('p',f))
CSS=open(P('templates','product.css')).read()
for x in D:
    w=W[x['w']]
    lo=lowest(x)
    gone=min((p[0] for p in x.get('pr',{}).values()),default=0) if not lo else 0   # 확인한 곳이 모두 품절이면 품절 전 가격
    price=f"{gone:,}원 <small>확인한 판매처 모두 품절 · 품절 전 가격</small>" if gone else f"{lo[0]:,}원 <small>판매처 {'최저가' if len({p[0] for p in x['pr'].values() if p[1]!=1})>1 else '판매가'} · {e(', '.join(lo[1]))}</small>" if lo else f"{won(x)} <small>국내 판매 예측가</small>" if x.get('y') else '가격 미정'
    rel=''.join(f"<li><b>{e(r[1])}</b> {e(fmk(r[0]))}</li>" for r in x['r']) or '<li>발매월 미확인</li>'
    feat=''.join(f"<li>{e(s)}</li>" for s in x.get('f',[]))
    sl=sorted([(n,)+shop_link(u,x,n) for n,u,c,_ in shops if c!='경품 중심' and n not in NOPE],key=lambda r:{'page':0,'search':1,'home':2}[r[2]])
    LB={'page':('pg','상품 페이지'),'search':('','에서 찾기'),'home':('hm','첫 화면')}
    shop=''.join(f'<a href="{e(u)}" rel="noopener" target="_blank" class="{LB[k][0]}">{e(n)}<small>{LB[k][1]}</small></a>' for n,u,k in sl if k!='page')
    plist=pricelist(x,{n:u for n,u,k in sl if k=='page'}) if any(r[2]=='page' for r in sl) else ''
    kw=x['q']
    _n=TODAY; _m=(lambda s:(int(s[:4])-_n.year)*12+int(s[5:7])-_n.month)
    past=bool(x['r']) and _m(x['r'][-1][0])< -18
    ss=[("" if w['n']==x.get('c') else f"{w['n']}의 ")+f"{jo(x.get('c') or '캐릭터','을','를')} {jo(x['sl'] if x['t']=='scale' and x['sl']!='비율 미표기' else ('스케일 피규어' if x['t']=='scale' else x['ln']),'으로','로')} 만든 {x['mk']} 피규어입니다."]
    if x.get('h') or x.get('sc') or x.get('pt'):
        ss.append(' '.join(filter(None,[f"높이는 {x['h']}입니다." if x.get('h') else '', f"원형은 {x['sc']}" + (f", 채색은 {x['pt']}입니다." if x.get('pt') else '입니다.') if x.get('sc') else ''])))
    if lo: ss.append(f"확인한 국내 판매처 가운데 가장 낮은 가격은 {lo[0]:,}원({', '.join(lo[1])})입니다.")
    if gone: ss.append(f"확인한 국내 판매처 {len(x['pr'])}곳에서는 품절입니다. 품절 전 가격은 {gone:,}원입니다.")
    if x.get('y'): ss.append((f"국내 판매가는 {won(x)}으로 예상됩니다." if not lo and not gone else '')+(f" 제조사 예약은 {x['dl']}에 마감{'됩니다' if x['dl']>=TODAY.isoformat() else '됐습니다'}." if x.get('dl') else ''))
    ss.append(f"{'재판 ' if len(x['r'])>1 and '재판' in x['r'][-1][1] else ''}발매월: {fmk(x['r'][-1][0])}." if x['r'] else "발매월은 아직 공식 페이지에서 확인되지 않았고, 확인되면 갱신됩니다.")
    nsim=sum(1 for y in D if y['w']==x['w'] and y['id']!=x['id'])
    if nsim: ss.append(f"이 사이트에 같은 원작({w['n']}) 피규어가 {nsim}개 더 기록되어 있습니다.")
    summ='<div class="sum"><h2>한눈에 보기</h2>'+''.join(f'<p>{e(t)}</p>' for t in ss if t.strip())+'</div>'
    det=''.join(f'<img src="{e(u)}" alt="{e(x["n"])} 상세 사진 {i+1}" loading="lazy" referrerpolicy="no-referrer">' for i,u in enumerate(x.get('g') or ([x['img']] if x.get('img') else [])))
    nimg=len(x.get('g') or ([1] if x.get('img') else []))
    sim=[y for y in D if y['w']==x['w'] and y['id']!=x['id']][:12]
    def cimg(y): return face(y) if y.get('img') else ''
    simh=''.join(f'<a class="cd" href="{e(y["id"])}.html"><span class="ci">{cimg(y)}</span><b>{e(y["n"])}</b><span>{won(y) if y.get("y") else "가격 미정"}</span></a>' for y in sim)
    lkh=''.join(f'<a class="cd" href="{e(y["id"])}.html"><span class="ci">{cimg(y)}</span><b>{e(y["n"])}</b><span>{won(y) if y.get("y") else "가격 미정"}</span></a>' for y in alike(x))
    desc=f"{x['n']} — {w['n']} {x['ln']}. "+(f"국내 예상가 {won(x)}. " if x.get('y') else '')+(f"발매 {fmk(x['r'][-1][0])}." if x['r'] else '')
    rows=[('원작',w['n']),('캐릭터',x.get('c') or '미확인'),('라인업',x['ln']),('스케일',x['sl']),('크기',x.get('h','미확인')),('원형',x.get('sc','미확인')),('채색',x.get('pt','미확인')),('제조사',x['mk'])]+([('제조사 정가',f"¥{x['y']:,}")] if x.get('y') else [])+([('예약 마감',x['dl']+' (제조사 기준)')] if x.get('dl') else [])+([('출하일',x['sd'][-1]+' (제조사 기준)')] if x.get('sd') else [])+([('국내 입고',x['ar'])] if x.get('ar') else [])+([('외형',' · '.join(looktext(x)))] if looktext(x) else [])
    img=face(x,2.6,x['n'],False)+(f'<button class="vw" id="vw" aria-pressed="false" data-u="{e(mainpic(x))}">전체 모습 보기</button>' if 'fc' in x and x['t']=='scale' and not x.get('vf') else '')
    gal=''.join(f'<button data-g="{e(u)}" aria-label="사진 {i+1}"><img src="{e(u)}" alt="{e(x["n"])} 사진 {i+1}" loading="lazy" referrerpolicy="no-referrer"></button>' for i,u in enumerate(x.get('g',[]))) if len(x.get('g',[]))>1 else ''
    page=f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(x['n'])} | 피규어리</title><meta name="description" content="{e(desc)}">
{og(x['n'],desc,f"p/{x['id']}.html",x.get('img',''))}{crumbs((w['n'],f"w/{x['w']}.html"),(x['n'],f"p/{x['id']}.html"))}
<meta name="color-scheme" content="dark"><meta name="theme-color" content="#191a1f"><link rel="icon" type="image/svg+xml" href="../assets/icon.svg?v=3"><link rel="apple-touch-icon" href="../assets/icon-180.png?v=3">
<link rel="canonical" href="{cfg['base']}/p/{x['id']}.html">
<link href="https://fonts.googleapis.com/css2?family=Gothic+A1:wght@400;700;800&display=swap" rel="stylesheet"><style>{CSS}</style></head><body>
<header class="hd"><div class="w"><a href="../index.html" id="bk" aria-label="피규어리로 돌아가기"><span aria-hidden="true">←</span>{LOGO}</a>{HN}</div></header>
<main class="w g"><div><div class="im" id="im">{img}</div>{f'<div class="gal" id="gal">{gal}</div><p class="f">사진 출처: 제조사 또는 공식 유통사 페이지</p>' if gal else ''}</div>
<div><small><a href="../w/{e(x['w'])}.html">{e(w['n'])}</a> · {e(x['ln'])}</small><h1>{e(x['n'])}</h1><button class="fav" id="fav" data-id="{e(x['id'])}">☆ 찜하기</button> <a class="fav" style="text-decoration:none;display:inline-flex;align-items:center" href="../index.html#diary-{e(x['id'])}">다이어리에서 일정 보기</a><p class="ms">{''.join(f'<a href="../c/{s_}.html">{e(c)}</a>' for s_,c in x.get('cp',[]))}{f'<a href="../k/{KS[x["mk"]]}.html">{e(x["mk"])}</a>' if x['mk'] in KS else f"<span>{e(x['mk'])}</span>"}<span>{e(x['sl'])}</span></p><p class="o">{e(x['o'])}</p><div class="p">{price}</div>
<dl>{''.join(f'<dt>{a}</dt><dd>{e(str(b))}</dd>' for a,b in rows)}</dl>
<section class="sum" id="buy"><h2>{"과거 판매품 · 재고와 중고 확인" if past else "국내 구매처"}</h2>{plist}{'<p class="f old">발매 후 18개월이 지난 상품입니다. 정식 유통이 끝났을 수 있어 판매처에 재고가 없거나 중고로만 구할 수 있습니다.</p>' if past else ""}<p class="f">“에서 찾기” 버튼은 “{e(kw)}” 검색 결과를 새 창으로 엽니다. 취급하지 않는 판매처에서는 결과가 없을 수 있습니다.</p><div class="sh">{shop}</div></section>
<p class="f">“약”이 붙은 가격은 국내 전문점 판매가와 제조사 정가를 비교한 평균 비율로 계산한 예측가이며 실제 판매가와 다를 수 있습니다. 이미지와 캐릭터의 권리는 제조사와 권리자에게 있습니다. 판매처 링크는 대가를 받지 않는 일반 링크입니다. <a href="{e(x['u'])}" rel="noopener">공식 상품 정보</a> · <a href="../privacy.html">개인정보처리방침</a></p></div>
<div class="gb">{summ}<section class="sum"><h2>발매 이력</h2><ul class="rl">{rel}</ul>{f'<p>{e(retext(x))}</p>' if retext(x) else ''}</section>{'<section class="sum"><h2>구성과 특징</h2><ul>'+feat+'</ul></section>' if feat else ''}</div></main>
<nav class="w tabs" aria-label="상품 정보 바로가기"><a href="#det">상세 사진</a><a href="#buy">구매처</a>{'<a href="#sim">같은 원작</a>' if simh else ''}{'<a href="#alike">비슷한 외형</a>' if lkh else ''}</nav>
<section class="w det" id="det"><h2>상세 사진 <small>공식 사진 {nimg}장</small></h2><div class="stack">{det}</div></section>
{f'<section class="w" id="sim"><h2>같은 원작의 다른 피규어 <small>{e(w["n"])}</small></h2><div class="cds">{simh}</div><p class="f"><a href="../w/{e(x["w"])}.html">{e(w["n"])} 피규어 {nsim+1}개 모두 보기</a>{''.join(f' · <a href="../c/{s_}.html">{e(c)} 피규어 {len(BC[(cgroup(x),c)])}개</a>' for s_,c in x.get('cp',[]) if len(BC[(cgroup(x),c)])!=nsim+1)}</p></section>' if simh else ''}
{f'<section class="w" id="alike"><h2>비슷한 외형의 피규어 <small>머리색·의상·특징 기준</small></h2><div class="cds">{lkh}</div></section>' if lkh else ''}
{'<div class="w ads"><div class="adb">광고</div><div class="adb">광고</div></div>' if ADS else ''}
<footer class="w f" style="padding:24px 16px 40px">피규어리 · 비공식 정보 사이트 · 이미지와 캐릭터의 권리는 각 제조사와 권리자에게 있습니다. <a href="../about.html">사이트 소개</a> · <a href="../privacy.html">개인정보처리방침</a></footer><script>{{const id='{x['id']}';document.getElementById('bk').onclick=ev=>{{if(document.referrer.startsWith(location.origin)&&history.length>1&&!document.referrer.includes('/p/')){{ev.preventDefault();history.back()}}}};const L=k=>{{try{{return JSON.parse(localStorage.getItem(k)||'[]')}}catch(e){{return[]}}}},S=(k,v)=>{{try{{localStorage.setItem(k,JSON.stringify(v))}}catch(e){{}}}};S('fa_recent',[id,...L('fa_recent').filter(i=>i!==id)].slice(0,20));const f=document.getElementById('fav'),paint=()=>{{const on=L('fa_fav').includes(id);f.textContent=on?'★ 찜함':'☆ 찜하기';f.classList.toggle('on',on)}};paint();f.onclick=()=>{{const v=L('fa_fav');S('fa_fav',v.includes(id)?v.filter(i=>i!==id):[id,...v]);paint()}}}}{{const g=document.getElementById('gal'),b=document.getElementById('im'),v=document.getElementById('vw'),f=b&&b.querySelector('.fcw,.nfw,.ph');
const full=u=>{{b.querySelectorAll('.full').forEach(n=>n.remove());if(f)f.hidden=true;const m=new Image();m.className='ph full';m.referrerPolicy='no-referrer';m.alt=document.querySelector('h1').textContent;m.src=u;b.prepend(m);if(v){{v.setAttribute('aria-pressed','true');v.textContent='얼굴 크게 보기'}}}};
if(v)v.onclick=()=>{{if(v.getAttribute('aria-pressed')==='true'){{b.querySelectorAll('.full').forEach(n=>n.remove());f.hidden=false;v.setAttribute('aria-pressed','false');v.textContent='전체 모습 보기'}}else full(v.dataset.u)}};
if(g)g.onclick=ev=>{{const q=ev.target.closest('[data-g]');if(q)full(q.dataset.g)}}}}</script></body></html>'''
    open(P('p',f"{x['id']}.html"),'w').write(page)
# ---- 원작별 페이지(w/)와 월별 발매 페이지(m/). 상품 데이터만으로 매번 새로 만든다 ----
THIS=TODAY.isoformat()[:7]
MINP=3   # 상품이 이보다 적은 페이지는 만들되 검색엔진에는 올리지 않는다
TN=[('scale','스케일 피규어'),('figma','figma'),('nendo','넨도로이드')]
vol=lambda x: round(x['y']*MUL[x['t']]/1000)*1000
last=lambda x: x['r'][-1][0] if x['r'] else ''
def opened(x): return bool(x.get('dl')) and x['dl']>=TODAY.isoformat()
def shipday(x,m=None):
    """그달의 제조사 출하일. 없으면 빈 문자열"""
    v=[d for d in x.get('sd',[]) if d[:7]==(m or last(x))]
    return v[-1] if v else ''
def out(x):   # 이미 나온 상품: 지난달까지의 발매월이거나, 이번 달 출하일이 지났음
    d=shipday(x); return bool(x['r']) and (last(x)<THIS or bool(d) and d<=TODAY.isoformat())
def prange(v):
    v=sorted(vol(x) for x in v if x.get('y'))
    if not v: return ''
    return f"약 {v[0]:,}원" if v[0]==v[-1] else f"약 {v[0]:,}원~{v[-1]:,}원"
def kinds(v): return ', '.join(f"{n} {c}개" for t_,n in TN if (c:=sum(1 for x in v if x['t']==t_)))
def card(x,sub):
    return f'<a class="cd" href="../p/{e(x["id"])}.html"><span class="ci">{face(x) if x.get("img") else ""}</span><b>{e(x["n"])}</b><small>{e(sub)}</small><span>{won(x) if x.get("y") else "가격 미정"}</span></a>'
def block(title,v,sub,note='',cut=0):
    """cut: 이보다 많으면 나머지를 접어 둔다(펼치기 전에는 사진을 받지 않는다)"""
    if cut and len(v)>cut+12:
        return block(title,v[:cut],sub,note).replace(f'<small>{cut}개</small>',f'<small>{len(v)}개</small>',1).removesuffix('</section>')+f'<details class="more"><summary>나머지 {len(v)-cut}개 더 보기</summary><div class="cds">{"".join(card(x,sub(x)) for x in v[cut:])}</div></details></section>'
    return f'<section class="w"><h2>{e(title)} <small>{len(v)}개</small></h2>{f"<p class=f>{e(note)}</p>" if note else ""}<div class="cds">{"".join(card(x,sub(x)) for x in v)}</div></section>' if v else ''
def facts(rows): return '<div class="sum facts"><dl>'+''.join(f'<dt>{e(a)}</dt><dd>{b}</dd>' for a,b in rows if b)+'</dl></div>'
def shell(path,title,desc,h1,body,index=True,img='',up=()):
    open(P(path),'w').write(f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} | 피규어리</title><meta name="description" content="{e(desc)}">{og(title,desc,path,img)}{crumbs(*up,(h1,path))}{'' if index else '<meta name="robots" content="noindex,follow">'}
<meta name="color-scheme" content="dark"><meta name="theme-color" content="#191a1f"><link rel="icon" type="image/svg+xml" href="../assets/icon.svg?v=3"><link rel="apple-touch-icon" href="../assets/icon-180.png?v=3">
<link rel="canonical" href="{cfg['base']}/{path}">
<link href="https://fonts.googleapis.com/css2?family=Gothic+A1:wght@400;700;800&display=swap" rel="stylesheet"><style>{CSS}</style></head><body>
<header class="hd"><div class="w"><a href="../index.html" id="bk" aria-label="피규어리 첫 화면">{LOGO}</a>{HN}</div></header>
<main><div class="w"><h1 class="lt">{e(h1)}</h1></div>{body}</main>
<footer class="w f" style="padding:24px 16px 40px">"약"이 붙은 가격은 국내 판매 예측가이며 실제 판매가와 다를 수 있습니다. 이미지와 캐릭터의 권리는 각 제조사와 권리자에게 있습니다. <a href="../about.html">사이트 소개</a> · <a href="../privacy.html">개인정보처리방침</a></footer></body></html>''')
for d in ('w','m','c','k'):
    os.makedirs(P(d),exist_ok=True)
    for f in os.listdir(P(d)): os.remove(P(d,f))
BW=collections.defaultdict(list); BM=collections.defaultdict(list)
for x in D:
    BW[x['w']].append(x)
    for m in {r[0] for r in x['r']}: BM[m].append(x)
# 월별 페이지는 1년 전부터만 만든다. 그 전은 기록이 드물어 '그달의 발매 목록'이라고 부를 수 없다
M0=f"{TODAY.year-1}-{TODAY.month:02d}"
MS=sorted(m for m in BM if m>=M0)
mlink=lambda m: f'<a href="../m/{m}.html">{fmk(m)}</a>' if m in MS else fmk(m)
wlink=lambda k: f'<a href="../w/{e(k)}.html">{e(W[k]["n"])}</a>'
extra=[]
def rsub(x):
    if not x['r']: return '발매월 미확인'
    d=shipday(x)
    return (md(d) if d and d[:4]==str(TODAY.year) else f"{d[:4]}년 {md(d)}" if d else fmk(last(x)))+(' 재판' if '재판' in x['r'][-1][1] else '')
def listing(path,n,v,more,up_,lead='',cut=0):
    """원작별·캐릭터별·제조사별 페이지가 함께 쓰는 본문: 예약 중 → 발매 예정 → 발매된 상품 → 발매월 미확인. more: 그 페이지에만 있는 정보 줄"""
    op=sorted((x for x in v if opened(x)),key=lambda x:(x['dl'],x['id']))
    up=sorted((x for x in v if not opened(x) and x['r'] and not out(x)),key=lambda x:(last(x),shipday(x) or '9',x['id']))
    old=sorted((x for x in v if not opened(x) and out(x)),key=lambda x:(last(x),x['id']),reverse=True)
    un=[x for x in v if not opened(x) and not x['r']]
    nx=sorted({last(x) for x in v if x['r'] and not out(x)})
    rows=[('상품',e(kinds(v)))]+[(f'{a.split()[0]} 예측가',prange([x for x in v if x['t']==t_])) for t_,a in TN]+[
        ('다음 발매',f"{mlink(nx[0])} · {sum(1 for x in v if last(x)==nx[0] and not out(x))}개" if nx else ''),
        ('예약 중',f"{len(op)}개, 가장 빠른 마감 {md(op[0]['dl'])}" if op else '')]+more
    ds=f"{lead or n} 피규어 {len(v)}개를 발매 시기와 가격으로 정리했습니다. {kinds(v)}."+(f" 다음 발매는 {fmk(nx[0])}입니다." if nx else '')
    body=f'<div class="w"><p class="f">{e(ds)}</p>{facts(rows)}</div>'+block('예약 중',op,lambda x:f"{md(x['dl'])} 마감 · {rsub(x)}",'마감일은 제조사 기준이며 판매처마다 다를 수 있습니다.',cut=cut)+block('발매 예정',up,rsub,cut=cut)+block('발매된 상품',old,rsub,cut=cut)+block('발매월 미확인',un,rsub,cut=cut)
    ok=len(v)>=MINP; shell(path,f'{lead or n} 피규어 목록과 발매 일정',ds,f'{n} 피규어',body,ok,next((x['img'] for x in op+up+old+un if x['t']=='scale' and x.get('img')),v[0].get('img','')),(up_,))
    if ok: extra.append(path)
clink=lambda k: f'<a href="../c/{CS[k]}.html">{e(k[1])}</a>'
klink=lambda m: f'<a href="../k/{KS[m]}.html">{e(m)}</a>' if m in KS else e(m)
def tops(c,link,n,unit):   # 많은 순으로 n개까지 잇고 나머지는 수만 적는다
    c=sorted(c.items(),key=lambda a:-a[1]); return ', '.join(f'{link(k)} {v}' for k,v in c[:n])+(f' 외 {len(c)-n}{unit}' if len(c)>n else '')
def chline(v,n):   # 원작의 캐릭터 줄: 페이지가 있는 캐릭터는 잇는다
    ch=collections.Counter((cgroup(x),c) for x in v for c in charsof(x) if c!=n)
    return ', '.join(clink(k) if k in CS else e(k[1]) for k,_ in ch.most_common(12))+(f' 외 {len(ch)-12}' if len(ch)>12 else '') if len(ch)>1 or any(k in CS for k in ch) else ''
for k,v in BW.items(): listing(f'w/{k}.html',W[k]['n'],v,[('캐릭터',chline(v,W[k]['n']))],('원작별 피규어','w/index.html'))
for k,v in BC.items():
    g_,c=k; sib=sorted((q for q in BC if q[0]==g_ and q!=k),key=lambda q:-len(BC[q]))
    listing(f'c/{CS[k]}.html',c,v,[('원작',tops(collections.Counter(x['w'] for x in v),wlink,6,'개 원작')),('제조사',tops(collections.Counter(x['mk'] for x in v),klink,6,'곳')),
        ('같은 원작',', '.join(clink(q) for q in sib[:12])+(f' 외 {len(sib)-12}' if len(sib)>12 else ''))],('캐릭터별 피규어','c/index.html'),c if c==g_ else f'{c} ({g_})',60)
for m,v in BK.items():
    listing(f'k/{KS[m]}.html',m,v,[('원작',tops(collections.Counter(x['w'] for x in v),wlink,10,'개 원작')),
        ('캐릭터',tops({q:n_ for q in BC if (n_:=sum(1 for x in BC[q] if x['mk']==m))>1},clink,10,'명'))],('제조사별 피규어','k/index.html'),'',60)
BAND=[(0,50000,'5만 원 미만'),(50000,100000,'5만~10만 원'),(100000,200000,'10만~20만 원'),(200000,300000,'20만~30만 원'),(300000,10**9,'30만 원 이상')]
for i,m in enumerate(MS):
    v=BM[m]; kd=lambda x:next(r[1] for r in reversed(x['r']) if r[0]==m)
    v=sorted(v,key=lambda x:(shipday(x,m) or '9',x['id']))
    wc=collections.Counter(x['w'] for x in v)
    re_=sum(1 for x in v if '재판' in kd(x))
    bd=[(b,c) for lo,hi,b in BAND if (c:=sum(1 for x in v if x.get('y') and lo<=vol(x)<hi))]
    past=m<THIS
    ds=f"{fmk(m)}에 {'발매된' if past else '발매되는'} 피규어 {len(v)}개입니다. {kinds(v)}."+(f" 이 가운데 {re_}개는 재판입니다." if re_ else '')
    sub=lambda x:(md(shipday(x,m))+' 출하' if shipday(x,m) else '날짜 미정' if not past else fmk(m))+(' · 재판' if '재판' in kd(x) else '')+(f" · {md(x['dl'])} 예약 마감" if opened(x) else '')
    rows=[('상품',e(kinds(v)))]+[(f'{a.split()[0]} 예측가',prange([x for x in v if x['t']==t_])) for t_,a in TN]+[
        ('가격대',e(', '.join(f'{b} {c}개' for b,c in bd))),
        ('원작',', '.join(f'{wlink(k)} {c}' for k,c in wc.most_common(10))+(f' 외 {len(wc)-10}개 원작' if len(wc)>10 else ''))]
    nav='<nav class="w mn" aria-label="다른 달">'+(f'<a href="{MS[i-1]}.html">‹ {fmk(MS[i-1])}</a>' if i else '<span></span>')+'<a href="index.html">전체 달</a>'+(f'<a href="{MS[i+1]}.html">{fmk(MS[i+1])} ›</a>' if i+1<len(MS) else '<span></span>')+'</nav>'
    body=f'<div class="w"><p class="f">{e(ds)} 이 사이트에 등록된 상품 기준이며, 발매월과 출하일은 제조사 기준입니다. 국내 입고는 보통 그보다 늦습니다.</p>{facts(rows)}</div>'+nav+''.join(block(a,[x for x in v if x['t']==t_],sub) for t_,a in TN)+nav
    ok=len(v)>=MINP; shell(f'm/{m}.html',f'{fmk(m)} 발매 피규어',ds,f'{fmk(m)} 발매 피규어',body,ok,next((x['img'] for x in v if x['t']=='scale' and x.get('img')),''),(('월별 발매 일정','m/index.html'),))
    if ok: extra.append(f'm/{m}.html')
row=lambda u,a,b: f'<a href="{e(u)}"><b>{e(a)}</b><small>{e(b)}</small></a>'
wl=sorted(BW,key=lambda k:(-len(BW[k]),W[k]['n']))
shell('w/index.html','원작별 피규어 목록',f'원작 {len(BW)}개의 피규어를 작품별로 모았습니다.','원작별 피규어',f'<div class="w"><p class="f">상품이 많은 원작부터 보여 줍니다.</p><div class="ls">'+''.join(row(k+'.html',W[k]['n'],kinds(BW[k])) for k in wl)+'</div></div>')
shell('c/index.html','캐릭터별 피규어 목록',f'피규어가 {MINC}개 이상 나온 캐릭터 {len(BC)}명을 모았습니다.','캐릭터별 피규어',f'<div class="w"><p class="f">피규어가 {MINC}개 이상 등록된 캐릭터를 많은 순서로 보여 줍니다. 이름이 같아도 원작이 다르면 따로 모읍니다.</p><div class="ls">'+''.join(row(CS[k]+'.html',k[1],(k[0]+' · ' if k[0]!=k[1] else '')+kinds(BC[k])) for k in sorted(BC,key=lambda k:(-len(BC[k]),k[1],k[0])))+'</div></div>')
shell('k/index.html','제조사별 피규어 목록',f'피규어 제조사 {len(BK)}곳의 상품을 모았습니다.','제조사별 피규어',f'<div class="w"><p class="f">이 사이트에 상품이 {MINC}개 이상 등록된 제조사를 많은 순서로 보여 줍니다. 제조사가 낸 모든 상품은 아닙니다.</p><div class="ls">'+''.join(row(KS[m]+'.html',m,kinds(BK[m])) for m in sorted(BK,key=lambda m:(-len(BK[m]),m)))+'</div></div>')
ml=[('발매 예정',[m for m in MS if m>=THIS]),('지난 발매',[m for m in reversed(MS) if m<THIS])]
shell('m/index.html','월별 피규어 발매 일정',f'{fmk(MS[0])}부터 {fmk(MS[-1])}까지 달마다 발매되는 피규어를 정리했습니다.' if MS else '월별 발매 일정','월별 발매 일정',''.join(f'<section class="w"><h2>{a}</h2><div class="ls">'+''.join(row(m+'.html',fmk(m),kinds(BM[m])) for m in l)+'</div></section>' for a,l in ml if l))
# 데이터로 보는 피규어: 계산과 문장은 tools/stats.py
import stats
os.makedirs(P('stats'),exist_ok=True)
try:
    _ds,_body=stats.page(D,W,BW,BM,BC,MS,vol,jo,out,TODAY,PM['checked'],clink,klink)
    shell('stats/index.html','피규어 가격대, 크기, 발매 통계',_ds,'데이터로 보는 피규어',_body)
except Exception as _x: print('::warning::통계 페이지를 만들지 못해 이전 것을 그대로 둠:',repr(_x))   # 통계 하나 때문에 매일 갱신이 멈추지 않게 한다
extra=['w/index.html','c/index.html','k/index.html','m/index.html','stats/index.html']+extra
urls=[cfg['base']+'/',cfg['base']+'/about.html']+[f"{cfg['base']}/{u}" for u in extra]+[f"{cfg['base']}/p/{x['id']}.html" for x in D]
open(P('sitemap.xml'),'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join(f'  <url><loc>{u}</loc></url>\n' for u in urls)+'</urlset>\n')
nf=open(P('templates','404.html')).read().replace('{BASE}',cfg['base']).replace('{LOGO}',LOGO)
open(P('404.html'),'w').write(nf)
open(P('robots.txt'),'w').write(f"User-agent: *\nAllow: /\nSitemap: {cfg['base']}/sitemap.xml\n")
pv=open(P('templates','privacy.html')).read().replace('{LOGO}',LOGO).replace('{MAIL}',f"{cfg['contact_user']}@{cfg['contact_host']}")
open(P('privacy.html'),'w').write(pv)
ab=open(P('templates','about.html')).read()
_t=collections.Counter(x['t'] for x in D); _y,_m,_d=PM['checked'].split('-')
_ps=sorted({n for x in D for n in x.get('pr',{})})
for k,v in {'PSHOPS':', '.join(_ps) or '아직 없음','LOGO':LOGO,'BASE':cfg['base'],'MAIL':f"{cfg['contact_user']}@{cfg['contact_host']}",'N':len(D),'S_ALL':sum(map(len,PM['samples'].values())),'CHECKED':f'{_y}년 {int(_m)}월 {int(_d)}일',
            **{f'N_{a.upper()}':_t[a] for a in MUL},**{f'M_{a.upper()}':b for a,b in MUL.items()},**{f'S_{a.upper()}':len(b) for a,b in PM['samples'].items()}}.items(): ab=ab.replace('{'+k+'}',str(v))
open(P('about.html'),'w').write(ab)
print(f"built: {len(D)} products ({sum(1 for x in D if x.get('raw'))} raw), {len(W)} works, {len(BC)} characters, {len(BK)} makers")
