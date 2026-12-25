"""국내 판매처 상품 짝짓기 (GitHub Actions에서 하루 1회, 판매처마다 몇 건씩만 실행)

판매처의 공개 상품 검색 페이지만 읽어서, 우리 상품과 확실히 같은 상품 하나를 찾았을 때만
그 판매처 상품 페이지 주소를 data/shoplinks.json에 저장한다.

지키는 것
- 각 판매처 robots.txt를 먼저 읽고, 읽지 못하거나 막혀 있으면 그 판매처는 건너뛴다.
- 요청 사이 10초 대기, 한 번 실행에 판매처마다 검색 MAX_Q회까지만.
- 상품 페이지 본문, 이미지, 가격은 저장하지 않는다. 주소와 판매처 상품명만 저장한다.
- 후보가 0개이거나 2개 이상이면 연결하지 않는다 (검색 결과 링크 유지).
"""
import json, os, re, sys, threading, time, html, datetime, urllib.request, urllib.parse, urllib.robotparser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kq import kq, query, P

UA = 'FigureArchiveBot/0.1 (+' + json.load(open(P('data', 'site.json')))['base'] + '/)'
DELAY = float(os.environ.get('SHOP_DELAY', '10'))
MAX_Q = int(os.environ.get('SHOP_MAX_Q', '25'))
RECHECK_DAYS = 28
SHOPS = {
    '매니아하우스': 'https://www.maniahouse.co.kr',
    '히어로타임': 'https://www.herotime.co.kr',
    '피규어프레소': 'https://www.figurepresso.com',
    '호비랜드푸치': 'https://www.hobbylandpuch.com',
    '오라오라피규어': 'https://oraora.kr',
}
SKIP_WORDS = ('넨도로이드돌', '넨도로이드 돌', '인형', '굿즈', '봉제', '중고', '랜덤', '러버', '마스코트', '아크릴', '키링', '쿠션', '플러스', '파츠', '교환', '특전만', '단품 특전')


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


def norm(t):
    return re.sub(r'[\s\-_:·.]', '', t.lower())


def nums(t):
    return set(re.findall(r'(?:넨도로이드|nendoroid|피그마|figma)\s*#?\s*(\d{3,4})', t, re.I))


MAKERS = {'굿스마일컴퍼니': ('굿스마일', 'goodsmile'), '굿스마일 아츠 상하이': ('굿스마일', 'goodsmile'), '굿스마일 아츠': ('굿스마일', 'goodsmile'), 'GOODSMILE RACING': ('굿스마일', 'goodsmile'),
          '맥스팩토리': ('맥스팩토리', '맥스펙토리', 'maxfactory'), 'Phat! Company': ('팻컴퍼니', '팟컴퍼니', '팻!', 'phat'), '카도카와': ('카도카와', 'kadokawa'), '애니플렉스': ('애니플렉스', 'aniplex'),
          '클레이넬': ('클레이넬', 'claynel'), '원더풀 웍스': ('원더풀웍스', 'wonderfulworks')}
OTHERS = ('코토부키야', '고토부키야', '후류', 'f:nex', 'fnex', '프리잉', 'freeing', '알터', 'alter', '메가하우스', '반다이', '타이토', '세가', '반프레스토', '아마쿠니', '플럼', 'plum', 'apex', '에이펙스', '미토스', 'myethos',
          '하비사쿠라', '하비재팬', '애니기프트', 'anigift', '골든헤드', 'goldenhead', '미유키', 'miyuki', '미메요이', 'dmm', '유니온', 'wings', '큐즈큐', 'quesq', '스피리테일', 'spiritale', '네온맥스', 'neonmax', '솔라레인', 'solarain', '애니메스터', '레인네코', 'bell', '벨파인')


def same_maker(x, n):
    """상품명에 다른 제조사가 적혀 있으면 False. 제조사가 안 적혀 있으면 통과."""
    mine = MAKERS.get(x.get('mk'), ())
    if any(norm(m) in n for m in mine):
        return True
    rest = [m for k, v in MAKERS.items() for m in v if m not in mine] + list(OTHERS)
    return not any(norm(m) in n for m in rest)


def version_ok(x, n):
    """우리 상품명에 버전·의상 표기가 있으면 그중 한 낱말은 판매처 상품명에도 있어야 한다."""
    t = re.sub(r'\[.*?\]|피규어|스케일|1/\d+|\((?:재판|\d차 예약)\)', ' ', x['n'])
    v = ' '.join(re.findall(r'\((.*?)\)', t)) + ' ' + re.sub(r'\(.*?\)', ' ', t).partition(':')[2]
    w = [norm(k) for k in re.split(r'[\s,&/]+', v) if len(norm(k)) >= 2 and not re.match(r'(?i)ver', k)]
    return not w or any(k in n for k in w)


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
    if not same_maker(x, n):
        return '제조사 다름'
    if not version_ok(x, n):
        return '버전 다름'
    theirs = nums(name)
    if my_num and theirs and not (my_num & theirs):
        return '번호 다름'
    return None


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
        def due(x):
            e = L.get(x['id'], {})
            v = e.get(shop)
            if not v:
                t = e.get('_tried', {}).get(shop)
                return not t or (today - datetime.date.fromisoformat(t)).days >= 7
            return (today - datetime.date.fromisoformat(v['t'])).days >= RECHECK_DAYS
        todo = [x for x in D if due(x)]
        # 아직 연결 안 된 것 → 예약 중이거나 앞으로 나올 것 → 스케일 순
        ym = today.isoformat()[:7]
        live = lambda x: today.isoformat() <= x.get('dl', '') or bool(x['r'] and x['r'][-1][0] >= ym)
        todo.sort(key=lambda x: (shop in L.get(x['id'], {}), not live(x), x['t'] != 'scale'))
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
                seen[q] = page
            page = seen[q]
            cands = results(base, page)
            why = []
            m = match(x, cands, why)
            ent = L.setdefault(x['id'], {})
            if m:
                ent.get('_tried', {}).pop(shop, None)
                ent[shop] = {'u': f'{base}/product/detail.html?product_no={m[0]}', 'n': m[1], 't': today.isoformat()}
                log(f'  연결 {shop} {x["id"]} "{q}" → {m[1]}')
            else:
                ent.pop(shop, None)
                ent.setdefault('_tried', {})[shop] = today.isoformat()
                log(f'  보류 {shop} {x["id"]} "{q}" 후보 {len(cands)}개 | {x["n"]} | {x.get("mk")}' + ''.join(f'\n      {b}: {c}' for b, c in why[:8]))
                if not cands:
                    log('      빈 결과 진단', len(page), len(re.findall('product_no=|/product/', page)), re.findall(r'<a[^>]+(?:product_no|/product/)[^>]*>', page)[:3])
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
            if pid in BY and not match(BY[pid], [('0', ent[k]['n'])]):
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
    log('저장: 연결', linked, '건')


if __name__ == '__main__':
    main()
