"""국내 판매처 상품 짝짓기 (GitHub Actions에서 주 1회 실행)

판매처의 공개 상품 검색 페이지만 읽어서, 우리 상품과 확실히 같은 상품 하나를 찾았을 때만
그 판매처 상품 페이지 주소를 data/shoplinks.json에 저장한다.

지키는 것
- 각 판매처 robots.txt를 먼저 읽고, 읽지 못하거나 막혀 있으면 그 판매처는 건너뛴다.
- 요청 사이 10초 대기, 한 번 실행에 판매처마다 검색 MAX_Q회까지만.
- 상품 페이지 본문, 이미지, 가격은 저장하지 않는다. 주소와 판매처 상품명만 저장한다.
- 후보가 0개이거나 2개 이상이면 연결하지 않는다 (검색 결과 링크 유지).
"""
import json, os, re, sys, time, html, datetime, urllib.request, urllib.parse, urllib.robotparser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kq import kq, P

UA = 'FigureArchiveBot/0.1 (+https://emailbypex-maker.github.io/figure-archive/)'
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


def match(x, cands):
    key = norm(kq(x))
    basic = '[basic]' in x['n'].lower() or 'basic' in (x.get('o') or '').lower()
    ratio = re.search(r'1/\d+', x.get('ln', '') + ' ' + x['n'])
    my_num = nums((x.get('ln') or '') + ' ' + (x.get('o') or ''))
    ok = []
    for no, name in cands:
        n = norm(name)
        wn = norm(W.get(x['w'], {}).get('n', ''))
        n_wo = n.replace(wn, ' ') if wn and wn not in key else n
        if key not in n_wo or any(w in name for w in SKIP_WORDS):
            continue
        if x['t'] == 'nendo':
            if '넨도로이드' not in name and 'nendoroid' not in n:
                continue
            if basic != ('베이직' in name or 'basic' in n):
                continue
        elif x['t'] == 'figma':
            if '피그마' not in name and 'figma' not in n:
                continue
        else:
            if any(w in n for w in ('넨도로이드', 'figma', '피그마', '팝업퍼레이드', 'popupparade', '경품')):
                continue
            r2 = re.search(r'1/\d+', name)
            if ratio and r2 and r2.group(0) != ratio.group(0):
                continue
        theirs = nums(name)
        if my_num and theirs and not (my_num & theirs):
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
    probe_saved = set()
    for shop, base in SHOPS.items():
        log('판매처:', shop)
        rp = robots(base)
        if rp is None:
            continue
        def due(x):
            e = L.get(x['id'], {})
            v = e.get(shop)
            if not v:
                t = e.get('_tried', {}).get(shop)
                return not t or (today - datetime.date.fromisoformat(t)).days >= 7
            return (today - datetime.date.fromisoformat(v['t'])).days >= RECHECK_DAYS
        todo = [x for x in D if due(x)]
        todo.sort(key=lambda x: (shop in L.get(x['id'], {}), x['t'] != 'scale'))
        n = 0
        for x in todo:
            if n >= MAX_Q:
                break
            q = kq(x)
            url = base + '/product/search.html?keyword=' + urllib.parse.quote(q)
            if not rp.can_fetch(UA, url):
                log('  robots.txt가 검색 페이지를 막음 → 이 판매처 중단')
                break
            try:
                page, final = get(url)
            except Exception as ex:
                log('  실패', q, ex)
                n += 1
                time.sleep(DELAY)
                continue
            n += 1
            if 'challenge' in final or 'cafe24.com/challenge' in page[:3000]:
                log('  봇 확인 화면 → 이 판매처 중단')
                break
            if shop not in probe_saved:
                os.makedirs(P('data', '_probe'), exist_ok=True)
                open(P('data', '_probe', f'shop_{shop}.html'), 'w', encoding='utf-8').write(page[:400000])
                probe_saved.add(shop)
            cands = results(base, page)
            m = match(x, cands)
            ent = L.setdefault(x['id'], {})
            if m:
                ent.get('_tried', {}).pop(shop, None)
                ent[shop] = {'u': f'{base}/product/detail.html?product_no={m[0]}', 'n': m[1], 't': today.isoformat()}
                log(f'  연결 {x["id"]} "{q}" → {m[1]}')
            else:
                ent.pop(shop, None)
                ent.setdefault('_tried', {})[shop] = today.isoformat()
                log(f'  보류 {x["id"]} "{q}" 후보 {len(cands)}개')
            time.sleep(DELAY)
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
