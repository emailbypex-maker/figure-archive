"""국내 판매처 상품 짝짓기 (GitHub Actions에서 하루 1회, 판매처마다 정해진 횟수만 실행)

판매처의 공개 상품 검색 페이지만 읽어서, 우리 상품과 확실히 같은 상품 하나를 찾았을 때만
그 판매처 상품 페이지 주소를 data/shoplinks.json에 저장한다.

지키는 것
- 각 판매처 robots.txt를 먼저 읽고, 읽지 못하거나 막혀 있으면 그 판매처는 건너뛴다.
- 요청 사이 10초 대기, 한 번 실행에 판매처마다 검색 MAX_Q회까지만.
- 상품 페이지는 열지 않는다. 검색 결과에 나온 주소, 상품명, 판매가, 품절 여부만 저장하고 본문과 이미지는 저장하지 않는다.
- 가격은 우리 상품과 같은 상품으로 연결된 것만 저장한다. 판매처의 전체 상품 목록이나 가격표를 모으지 않는다.
- 제조사, 버전, 비율, 입고 시기가 맞는 후보가 하나로 좁혀지지 않으면 연결하지 않는다 (검색 결과 링크 유지).
"""
import json, os, re, sys, threading, time, html, datetime, urllib.request, urllib.parse, urllib.robotparser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kq import kq, query, P

UA = 'FigureArchiveBot/0.1 (+' + json.load(open(P('data', 'site.json')))['base'] + '/)'
DELAY = float(os.environ.get('SHOP_DELAY', '10'))
MAX_Q = int(os.environ.get('SHOP_MAX_Q', '25'))
# 다시 찾는 간격(일): (연결됨, 예약 중이거나 앞으로 나올 상품) → 일수. 연결된 것은 가격이 바뀌므로 더 자주 본다
RECHECK = {(True, True): 4, (True, False): 8, (False, True): 7, (False, False): 28}
# 오라오라피규어는 뺐다: 검색에 넨도로이드·미쿠가 하나도 나오지 않아 이 사이트의 상품을 취급하지 않는 것으로 보인다 (2026-12-25 확인)
SHOPS = {
    '매니아하우스': 'https://www.maniahouse.co.kr',
    '히어로타임': 'https://www.herotime.co.kr',
    '피규어프레소': 'https://www.figurepresso.com',
    '호비랜드푸치': 'https://www.hobbylandpuch.com',
}
SKIP_WORDS = ('넨도로이드돌', '넨도로이드 돌', '인형', '굿즈', '봉제', '중고', '랜덤', '러버', '마스코트', '아크릴', '키링', '쿠션', '플러스', '파츠', '교환', '특전만', '단품 특전',
              '허기', '허깅', 'Huggy', '치비피규어', '쵸코푸니', '누들스토퍼', '룩업', '캔뱃지', '스탠드', '태피스트리', '머그', '리퍼', '파손', '데미지', '프라모델')


def log(*a):
    print(*a, flush=True)


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ko-KR,ko;q=0.9'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', 'replace'), r.geturl()


def robots(base):
    rp = urllib.robotparser.RobotFileParser()
    try:
        txt, _ = get(base + '/robots.txt')
    except Exception as ex:
        log('  robots.txt 읽기 실패 → 건너뜀:', base, ex)
        return None
    rp.parse(txt.splitlines())
    log('  robots.txt', base, 'Crawl-delay', rp.crawl_delay(UA))
    return rp


def products():
    s = open(P('index.html'), encoding='utf-8').read()
    i = s.index('const D=')
    return json.loads(s[i + 8:s.index(';\n', i)])


def works():
    s = open(P('index.html'), encoding='utf-8').read()
    i = s.index('const W=')
    return json.loads(s[i + 8:s.index(';', s.index('}};', i)) if '}};' in s[i:i+200000] else s.index(';\n', i)])


try:
    W = works()
except Exception:
    W = {}


def clean(t):
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
    t = re.sub(r'상품명\s*:?', ' ', t)
    return re.sub(r'\s+', ' ', t).strip(' :')


def results(base, page):
    """검색 결과에서 (상품번호, 상품명) 목록"""
    out = {}
    for m in re.finditer(r'<a[^>]+href="([^"]*?(?:/product/[^"]*?/(\d+)/category/|product_no=(\d+))[^"]*)"[^>]*>(.*?)</a>', page, re.S):
        no = m.group(2) or m.group(3)
        name = clean(m.group(4))
        if len(name) > len(out.get(no, '')):
            out[no] = name
    return [(no, n) for no, n in out.items() if len(n) >= 4]


def won(t):
    m = re.search(r'(\d[\d,]{2,})\s*원', t)
    return int(m[1].replace(',', '')) if m else None


def prices(page):
    """검색 결과의 상품 칸마다 판매가와 품절 여부: {상품번호: (가격 또는 None, 품절 여부)}"""
    out = {}
    page = re.sub(r'<!--.*?-->', ' ', page, flags=re.S)   # 화면에 보이지 않는 칸의 값은 읽지 않는다
    for b in re.split(r'(?=<li[^>]+id="anchorBoxId_\d+")', page)[1:]:
        no = re.match(r'<li[^>]+id="anchorBoxId_(\d+)"', b)[1]
        rows = {}
        for m in re.finditer(r'<strong class="title[^"]*">(.*?)</strong>(.*?)</li>', b, re.S):
            rows[clean(m[1])] = clean(m[2])
        p = won(rows.get('할인판매가', '')) or won(rows.get('판매가', ''))
        if not p:   # 항목 이름 없이 가격만 굵게 적는 판매처. 할인가가 따로 있으면 낮은 쪽이 실제 판매가
            v = [w for w in map(won, re.findall(r'<strong class="grid"\s*>(.*?)</strong>', b, re.S)) if w]
            p = min(v) if v else None
        so = bool(re.search(r'alt="[^"]*품절|<img[^>]+src="[^"]*sold_?out|>\s*(?:일시)?품절\s*<|promotion_soldout">\s*<a[^>]*>\s*<img', b, re.I))
        out[no] = (p, so)
    return out


# 같은 뜻인데 판매처마다 다르게 적는 말을 하나로 맞춘다
SAME = (('양신금년', '춘절'), ('파자마', '잠옷'), ('제로그래비티', 'zerogravity'), ('10thanniversary', '10주년'), ('라이트노벨', '원작'), ('물장구', '물놀이'), ('switch', '스위치'), ('버니', '바니'), ('candy', '캔디'),
        ('vacation', '바캉스'), ('클리어마린캄', 'clearmarinecalm'), ('메모리얼로비', '메모리얼로비'), ('핼러윈', '할로윈'), ('신년', '새해'), ('에포트리스', 'effortless'), ('치어리더', '치어리딩'), ('웨딩드레스', '웨딩'))


def norm(t):
    t = re.sub(r'(^|\])\s*팟 ', r'\1팟컴퍼니 ', t)
    t = re.sub(r'[\s\-_:·.☆♪~()\[\]]', '', t.lower())
    for a, b in SAME:
        t = t.replace(a, b)
    return t


# 의상·버전을 가르는 말. 판매처 이름에만 있으면 같은 캐릭터의 다른 상품으로 본다
KINDS = ('수영복', '바니', '교복', '드레스', '웨딩', '메이드', '잠옷', '아이돌', '유카타', '기모노', '새해', '산타', '크리스마스', '할로윈', '발렌타인', '메모리얼로비', '원작판', '체육복', '무장', '온천', '캔디', '치어리딩', '스카쟌',
         '메구밍', '삿포로', '레이싱', '데포르메', '2018', '2019', '2020', '2021', '2022', '2023', '2024', '2025', '2026', '2027', '10주년', '15주년', '20주년', '한정판', '하우스와이프', '바캉스', '물놀이')


def extra_kind(x, name, n):
    w = norm(W.get(x['w'], {}).get('n', ''))
    mine = norm(x['n'] + ' ' + (x.get('o') or '') + ' ' + (x.get('c') or ''))
    rest = norm(re.sub(r'\[[^\]]*\]|\([^)]*(?:입고|결제|특전)[^)]*\)', ' ', name)).replace(w, ' ') if w else n
    return next((k for k in KINDS if k in rest and k not in mine and k not in w), None)


def months(a, b):
    return (int(a[:4]) - int(b[:4])) * 12 + int(a[5:7]) - int(b[5:7])


def timing_ok(x, name):
    """판매처가 적은 입고 시기가 우리 상품의 발매월과 맞는지. 적혀 있지 않으면 통과."""
    if not x['r']:
        return True
    rel = x['r'][-1][0]
    m = re.search(r'(\d\d)년\s*(\d{1,2})월\s*입하', name)
    if m:
        return -8 <= months(f'20{m[1]}-{int(m[2]):02d}', rel) <= 10
    if '입고완료' in name:   # 아직 나오지 않은 상품이 이미 들어와 있을 수 없다
        return months(rel, datetime.date.today().isoformat()[:7]) <= 0
    return True


def nums(t):
    return set(re.findall(r'(?:넨도로이드|nendoroid|피그마|figma)\s*#?\s*(\d{3,4})', t, re.I))


MAKERS = {'S-FIRE': ('s-fire', 'sfire', '에스파이어'), '포니캐년': ('포니캐년', '포니캐니언', 'ponycanyon'), '엔소토이즈': ('엔소토이즈', '엔소우토이즈', 'ensoutoys'), 'ABC 애니메이션': ('abc애니메이션', 'abcanimation'), '웨이브': ('웨이브', 'wave'), '윙': ('윙', 'wing'), '인텔리전트 시스템즈': ('인텔리전트', 'intelligentsystems'), 'PROOF': ('proof', '프루프'), '메가하우스': ('메가하우스', 'megahouse'), '스퀘어 에닉스': ('스퀘어에닉스', 'squareenix'), '코토부키야': ('코토부키야', '고토부키야', 'kotobukiya'), '프라임1 스튜디오': ('프라임1', '프라임원', 'prime1'), '후류': ('후류', 'furyu', 'fnex', 'f:nex'), '미토스': ('미토스', 'myethos'), '유니온 크리에이티브': ('유니온', 'unioncreative'), '굿스마일컴퍼니': ('굿스마일', 'goodsmile', 'gsc', 'gs컬렉션'), '굿스마일 아츠 상하이': ('굿스마일', 'goodsmile'), '굿스마일 아츠': ('굿스마일', 'goodsmile'), '굿스마일 레이싱': ('굿스마일', 'goodsmile'),
          '맥스팩토리': ('맥스팩토리', '맥스펙토리', 'maxfactory'), '팻 컴퍼니': ('팻컴퍼니', '팟컴퍼니', '팻!', 'phat', '펫컴퍼니'), '카도카와': ('카도카와', 'kadokawa'), '애니플렉스': ('애니플렉스', 'aniplex'),
          '클레이넬': ('클레이넬', '크레넬', 'claynel'), '원더풀 웍스': ('원더풀웍스', '월더플웍스', '원더풀스', 'wonderfulworks'), '브로콜리': ('브로콜리', 'broccoli'), 'SSR FIGURE': ('ssr',), 'BROCCOLI': ('브로콜리', 'broccoli'),
          'DMM 팩토리': ('dmm',), '솔라레인': ('솔라레인', 'solarain'), '인피니티 스튜디오': ('인피니티스튜디오', 'infinitystudio'), '미유키': ('미유키', 'miyuki'), '클락웍스': ('클락웍스', 'klockworx'), '루미너스 박스': ('루미너스박스', 'luminousbox')}
OTHERS = ('코토부키야', '고토부키야', '후류', 'f:nex', 'fnex', '프리잉', 'freeing', '알터', 'alter', '메가하우스', '반다이', '타이토', '세가', '반프레스토', '아마쿠니', '플럼', 'plum', 'apex', '에이펙스', '미토스', 'myethos',
          '하비사쿠라', '하비재팬', '애니기프트', 'anigift', '골든헤드', 'goldenhead', '미유키', 'miyuki', '미메요이', 'dmm', '유니온', 'wings', '큐즈큐', 'quesq', '스피리테일', 'spiritale', '네온맥스', 'neonmax', '솔라레인', 'solarain', '애니메스터', '레인네코', 'bell', '벨파인', 'wing', 'lucrea', '루크리아', '캐러애니', '시스템', 'vivit', '미라이미라', 'miraimira', '큐즈q', 'ktmodel', '소요쿠샤', '하비스톡', '디자인코코', '시부야스크램블', 'ssf',
          '스피리테일', '핫제너럴토이', '유니크', '토이즈웍스', '비스타', '브로콜리', 'broccoli', '풀크라', '플크라', 'pulchra', '울트라맨', '스튜디오', '애니메이트', '총판')


def same_maker(x, n):
    """우리 제조사가 적혀 있으면 1, 다른 제조사가 적혀 있으면 False, 아무 제조사도 없으면 None"""
    mine = MAKERS.get(x.get('mk'), (x.get('mk') or '-',))
    if any(norm(m) in n for m in mine):
        return 1
    rest = [m for k, v in MAKERS.items() for m in v if m not in mine] + list(OTHERS)
    return False if any(norm(m) in n for m in rest) else None


def version_words(x):
    """우리 상품명의 버전·의상 표기: 괄호 안, 콜론 뒤, "… Ver." 앞의 말"""
    t = re.sub(r'\[.*?\]|피규어|스케일|1/\d+|\((?:재판|\d차 예약)\)|온라인 한정|리뉴얼 패키지판|SSR FIGURE|G\.S\. Collection', ' ', x['n'])
    flat = re.sub(r'\(.*?\)', ' ', t)
    v = ' '.join(re.findall(r'\((.*?)\)', t)) + ' ' + flat.partition(':')[2]
    if ':' not in flat and re.search(r'(?i)\bver\b', flat):
        v += ' ' + re.split(r'(?i)\bver\b', flat)[0].replace(x.get('c') or '\0', ' ')
    me = norm((x.get('c') or '') + W.get(x['w'], {}).get('n', ''))
    return [k for k in map(norm, re.split(r'[\s,&/"]+', v)) if len(k) >= 2 and not k.startswith('ver') and k not in me]


def version_ok(x, n):
    """버전 표기가 있으면 그중 한 낱말은 판매처 상품명에도 있어야 한다. 표기가 없으면 None"""
    w = version_words(x)
    return any(k in n for k in w) if w else None


def reject(x, name, n, basic, ratio, my_num):
    """이름은 들어맞지만 다른 상품으로 보는 이유. 없으면 None"""
    if any(w in name for w in SKIP_WORDS):
        return '제외 낱말'
    if x['t'] == 'nendo':
        if '넨도로이드' not in name and 'nendoroid' not in n:
            return '넨도로이드 아님'
        if basic != ('베이직' in name or 'basic' in n):
            return '베이직 여부'
    elif x['t'] == 'figma':
        if '피그마' not in name and 'figma' not in n:
            return 'figma 아님'
    else:
        if any(w in n for w in ('넨도로이드', 'figma', '피그마', '팝업퍼레이드', 'popupparade', '경품')):
            return '스케일 아님'
        r2 = re.search(r'1/\d+', name)
        if ratio and r2 and r2.group(0) != ratio.group(0):
            return '비율 다름'
    v = lambda t: set(re.findall(r'(?<!\d)[2-9]\.0', t))
    if v(name) != v(x['n'] + ' ' + (x.get('o') or '')):
        return '세대 다름'
    mk, ver = same_maker(x, n), version_ok(x, n)
    if mk is False and not (x['t'] != 'scale' and '총판' in name):
        return '제조사 다름'
    if ver is False:
        return '버전 다름'
    if x['t'] == 'scale' and not mk and not ver:
        return '제조사도 버전도 확인 안 됨'
    if '재판' in name and '재판' not in x['n'] and not any('재판' in v[1] for v in x['r']):
        return '재판 여부 다름'
    k = extra_kind(x, name, n)
    if k:
        return '우리 상품에 없는 표기 ' + k
    if not timing_ok(x, name):
        return '입고 시기 다름'
    theirs = nums(name)
    if my_num and theirs and not (my_num & theirs):
        return '번호 다름'
    return None


def odd_price(x, p):
    """제조사 정가(엔)로 본 값의 절반보다 싸거나 두 배보다 비싸면 다른 상품으로 본다. 1엔당 9.4원은 tools/build.py가 구하는 중간 비율"""
    return bool(p and x.get('y') and not .5 < p / (x['y'] * 9.4) < 2)


def match(x, cands, why=None):
    why = why if why is not None else []
    key = norm(kq(x))
    basic = '[basic]' in x['n'].lower() or 'basic' in (x.get('o') or '').lower()
    ratio = re.search(r'1/\d+', x.get('ln', '') + ' ' + x['n'])
    my_num = nums((x.get('ln') or '') + ' ' + (x.get('o') or ''))
    ok = []
    for no, name in cands:
        n = norm(name)
        wn = norm(W.get(x['w'], {}).get('n', ''))
        n_wo = n.replace(wn, ' ') if wn and wn not in key else n
        if key not in n_wo:
            continue
        bad = reject(x, name, n, basic, ratio, my_num)
        why.append((bad or '통과', name))
        if bad:
            continue
        ok.append((no, name))
    if len(ok) > 1:   # 우리 제조사가 분명히 적힌 것, 재판 여부가 같은 것 순으로 하나가 앞설 때만 고른다
        mk = [norm(m) for m in MAKERS.get(x.get('mk'), ())]
        rank = lambda c: (any(m in norm(c[1]) for m in mk), ('재판' in c[1]) == ('재판' in x['n']))
        top = max(map(rank, ok))
        ok = [c for c in ok if rank(c) == top]
    return ok[0] if len(ok) == 1 else None


def main():
    path = P('data', 'shoplinks.json')
    try:
        L = json.load(open(path, encoding='utf-8'))
    except Exception:
        L = {}
    D = [x for x in products() if x['t'] in ('nendo', 'scale', 'figma')]
    today = datetime.date.today()
    def run(shop, base):
        log('판매처:', shop)
        rp = robots(base)
        if rp is None:
            return
        ym = today.isoformat()[:7]
        live = lambda x: today.isoformat() <= x.get('dl', '') or bool(x['r'] and x['r'][-1][0] >= ym)
        def due(x):
            e = L.get(x['id'], {})
            v = e.get(shop)
            t = v['t'] if v else e.get('_tried', {}).get(shop)
            if v and 'pt' not in v:   # 연결은 됐는데 가격을 아직 읽지 않은 것부터
                return 99
            days = (today - datetime.date.fromisoformat(t)).days if t else 0
            return days / RECHECK[bool(v), live(x)] if t else 50
        # 볼 때가 된 것 중 많이 밀린 것 → 예약 중이거나 앞으로 나올 것 → 스케일 순
        todo = [x for x in D if due(x) >= 1]
        todo.sort(key=lambda x: (-due(x), not live(x), x['t'] != 'scale'))
        num = lambda u: u.rsplit('product_no=', 1)[-1]
        def note_prices(page):
            """이미 연결된 우리 상품이 이 검색 결과에 함께 나왔으면 가격과 품절 여부를 새로 적는다"""
            got = prices(page)
            for ent in L.values():
                v = ent.get(shop)
                if v and num(v['u']) in got:
                    p, so = got[num(v['u'])]
                    v.update(p=p, so=so, pt=today.isoformat())
            return got
        n, seen = 0, {}
        for x in todo:
            if n >= MAX_Q:
                break
            q = query(x, W.get(x['w'], {}).get('n', ''))
            url = base + '/product/search.html?keyword=' + urllib.parse.quote(q)
            if not rp.can_fetch(UA, url):
                log('  robots.txt가 검색 페이지를 막음 → 이 판매처 중단:', shop)
                break
            hit = q in seen   # 같은 검색어(같은 캐릭터의 다른 상품)는 한 번만 요청한다
            if not hit:
                n += 1
                try:
                    page, final = get(url)
                except Exception as ex:
                    log('  실패', shop, q, ex)
                    time.sleep(DELAY)
                    continue
                if 'challenge' in final or 'cafe24.com/challenge' in page[:3000]:
                    log('  봇 확인 화면 → 이 판매처 중단:', shop)
                    break
                seen[q] = (page, note_prices(page))
            page, got = seen[q]
            cands = results(base, page)
            why = []
            m = match(x, cands, why)
            if m and odd_price(x, got.get(m[0], (None,))[0]):
                why.append((f'가격이 정가와 크게 다름({got[m[0]][0]}원)', m[1]))
                m = None
            ent = L.setdefault(x['id'], {})
            if m:
                ent.get('_tried', {}).pop(shop, None)
                ent[shop] = {'u': f'{base}/product/detail.html?product_no={m[0]}', 'n': m[1], 't': today.isoformat()}
                p, so = got.get(m[0], (None, False))
                ent[shop].update(p=p, so=so, pt=today.isoformat())
                log(f'  연결 {shop} {x["id"]} "{q}" → {m[1]} | {p}원{" 품절" if so else ""}')
            else:
                ent.pop(shop, None)
                ent.setdefault('_tried', {})[shop] = today.isoformat()
                log(f'  보류 {shop} {x["id"]} "{q}" 후보 {len(cands)}개 | {x["n"]} | {x.get("mk")}' + ''.join(f'\n      {b}: {c}' for b, c in why[:8]))
            if not hit:
                time.sleep(DELAY)

    # 판매처끼리는 동시에 읽되, 한 판매처 안에서는 요청 사이 DELAY초를 지킨다
    th = [threading.Thread(target=run, args=a) for a in SHOPS.items()]
    for t in th:
        t.start()
    for t in th:
        t.join()
    # 이미 연결된 것도 지금 규칙으로 다시 대조해 어긋나면 푼다
    BY = {x['id']: x for x in D}
    for pid, ent in L.items():
        for k in [k for k in ent if not k.startswith('_')]:
            if pid in BY and (not match(BY[pid], [('0', ent[k]['n'])]) or odd_price(BY[pid], ent[k].get('p'))):
                log('  재대조 실패 → 연결 해제', pid, k, ent[k]['n'])
                ent.pop(k)
    # 판매처끼리 넨도로이드·figma 번호가 엇갈리면 그 상품은 전부 연결하지 않는다
    for pid, ent in L.items():
        got = {k: v for k, v in ent.items() if not k.startswith('_')}
        ns = set()
        for v in got.values():
            ns |= nums(v['n'])
        if len(ns) > 1:
            log(f'  번호 엇갈림 {pid} {sorted(ns)} → 연결 해제')
            for k in got:
                ent.pop(k)
            ent['_conflict'] = sorted(ns)
    json.dump(L, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    linked = sum(1 for v in L.values() for k in v if not k.startswith('_'))
    log('저장: 연결', linked, '건, 가격', sum(1 for v in L.values() for k, w in v.items() if not k.startswith('_') and w.get('p')), '건')


if __name__ == '__main__':
    main()
