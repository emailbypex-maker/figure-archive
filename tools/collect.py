"""굿스마일컴퍼니 공식 사이트에서 상품의 '사실 정보'만 모아 data/collected.json 에 쌓는다.

지키는 원칙 (굿스마일 이용약관 제13조: 서버 부정 접근 금지, 서비스 운영 방해 금지)
- robots.txt 를 매번 읽고, 허용되지 않은 주소는 가져오지 않는다.
- 상품 주소는 sitemap(있을 때)과, 이미 방문한 공식 페이지에 걸린 상품 링크에서만 얻는다.
  번호를 하나씩 대입해 보는 방식은 쓰지 않는다.
- 요청 사이에 DELAY 초를 쉬고, 한 번 실행에 MAX_PAGES 개까지만 가져온다.
- 페이지 원본(HTML)은 저장하지 않는다. 읽고 바로 버린다.
- 이미지 파일은 내려받지 않는다. 공식 이미지 주소만 기록한다.
- 가져오는 값은 상품명, 시리즈, 제조사, 가격, 발매월, 사양 같은 사실 정보뿐이다. 설명 문구는 저장하지 않는다.
- 성인 대상 표시가 있는 상품은 건너뛴다.
- 범위: 스케일 피규어, 넨도로이드, figma (A안)
"""
import json, os, re, sys, time, html, gzip
import urllib.request, urllib.robotparser, urllib.error
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'collected.json')
SITE = 'https://www.goodsmile.com'
UA = 'FigureArchiveBot/0.1 (+' + json.load(open(os.path.join(ROOT, 'data', 'site.json')))['base'] + '/)'
DELAY = float(os.environ.get('DELAY', '4'))
MAX_PAGES = int(os.environ.get('MAX_PAGES', '120'))
PRODUCT_RE = re.compile(r'^https://www\.goodsmile\.com/en/product/(\d+)')
LINK_RE = re.compile(r'(?:https://www\.goodsmile\.com)?/en/product/(\d+)')
SEEDS = [SITE + '/en', SITE + '/en/products'] + [f'{SITE}/en/search?search_category={c}' for c in (1, 2, 6, 12, 84)]
SCALE_RE = re.compile(r'/en/product/(\d+)/[^"\s]*?Scale', re.I)


def log(*a):
    print(*a, flush=True)


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en'})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
        if url.endswith('.gz') or r.headers.get('Content-Encoding') == 'gzip':
            data = gzip.decompress(data)
        return data.decode('utf-8', 'replace')


def load_state():
    if os.path.exists(OUT):
        return json.load(open(OUT))
    return {'items': {}, 'runs': []}


def robots():
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(SITE + '/robots.txt')
    try:
        txt = get(SITE + '/robots.txt')
        rp.parse(txt.splitlines())
        maps = re.findall(r'(?im)^\s*sitemap:\s*(\S+)', txt)
    except urllib.error.HTTPError as e:
        log('robots.txt HTTP', e.code)
        if e.code in (401, 403) or e.code >= 500:
            return None, []          # 접근 거부 또는 서버 오류: 아무것도 가져오지 않는다
        rp.parse([])                 # 그 밖의 4xx: robots.txt 없음으로 보고 허용
        maps = []
    except Exception as e:
        log('robots.txt 읽기 실패:', e)
        return None, []
    return rp, maps or [SITE + '/sitemap.xml']


def sitemap_products(rp, maps, limit_maps=40):
    seen, out, queue = set(), [], list(maps)
    while queue and len(seen) < limit_maps:
        sm = queue.pop(0)
        if sm in seen or not rp.can_fetch(UA, sm):
            continue
        seen.add(sm)
        try:
            xml = get(sm)
        except Exception as e:
            log('sitemap 실패', sm, e)
            continue
        time.sleep(DELAY)
        locs = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', xml)
        if '<sitemapindex' in xml:
            queue += [l for l in locs if 'product' in l or 'en' in l] or locs
        else:
            out += [l for l in locs if PRODUCT_RE.match(l)]
    return list(dict.fromkeys(out))


def text_of(h):
    h = re.sub(r'(?is)<(script|style|noscript)[^>]*>.*?</\1>', ' ', h)
    h = re.sub(r'(?s)<br\s*/?>|</(p|div|li|dt|dd|h\d|tr)>', '\n', h)
    t = html.unescape(re.sub(r'(?s)<[^>]+>', ' ', h))
    return re.sub(r'[ \t\r\f\v]+', ' ', t)


def meta(h, prop):
    m = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]+content=["\']([^"\']+)' % re.escape(prop), h, re.I) \
        or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']%s["\']' % re.escape(prop), h, re.I)
    return html.unescape(m.group(1)).strip() if m else ''


def field(t, label):
    m = re.search(r'\n\s*%s\s*\n\s*-?\s*([^\n]{1,200})' % label, t)
    return m.group(1).strip(' -') if m else ''


def js_release(h):
    """상품 페이지 스크립트의 releaseDate 값과 구 사이트 사양(legacySpecs)에서 발매월을 읽는다"""
    out = []
    m = re.search(r'const releaseDate = "([^"]*)"', h)
    vals = [m.group(1)] if m and m.group(1).strip() else []
    lm = re.search(r'const legacySpecs = (\[.*?\]);', h, re.S)
    if lm:
        try:
            for sp in json.loads(lm.group(1)):
                txt = json.dumps(sp, ensure_ascii=False)
                if re.search(r'release|発売', txt, re.I):
                    vals.append(txt)
        except Exception:
            pass
    for v in vals:
        v = v.encode().decode('unicode_escape', 'ignore') if '\\u' in v else v
        for a, b in re.findall(r'(\d{4})[/.\-年]\s*(\d{1,2})', v):
            if 1990 < int(a) < 2100 and 1 <= int(b) <= 12:
                out.append([f'{a}-{int(b):02d}', '최초'])
        for b, a in re.findall(r'\b(\d{1,2})/(\d{4})\b', v):
            if 1990 < int(a) < 2100 and 1 <= int(b) <= 12:
                out.append([f'{a}-{int(b):02d}', '최초'])
    return out


def releases(t, h=''):
    out = js_release(h) if h else []
    for m in re.finditer(r'(?:(\(Rerelease\))[^\n]*?)?Release Date:\s*(\d{2})/(\d{4})', t):
        out.append([f'{m.group(3)}-{m.group(2)}', '재판' if m.group(1) else '최초'])
    if not out:
        m = re.search(r'Release Date\s*\n?\s*(\d{4})/(\d{2})', t)
        if m:
            out.append([f'{m.group(1)}-{m.group(2)}', '최초'])
    out = sorted({tuple(r) for r in out})
    # 재판 표기가 없는 이른 날짜를 최초로, 나머지는 재판으로 정리
    res = []
    for i, (d, k) in enumerate(out):
        res.append([d, '최초' if i == 0 else ('재판' if k == '재판' else '일반 예약분')])
    return res


def classify(name, spec):
    n = name.lower()
    if 'nendoroid' in n and 'doll' not in n and 'more' not in n and 'surprise' not in n:
        num = re.search(r'\n\s*(\d{3,4})\s*\n', spec)
        return 'nendo', 'Nendoroid' + (f' #{num.group(1)}' if num else '')
    if n.startswith('figma'):
        return 'figma', 'figma'
    m = re.search(r'1/(\d+(?:\.\d+)?)\s*scale', spec, re.I)
    if m:
        return 'scale', f'1/{m.group(1)} scale'
    return None, ''


SAFE_MAKERS = ('good smile company', 'max factory', 'good smile arts shanghai', 'good smile arts',
               'claynel', 'ssr figure', 'aniplex', 'sushing', 'wonderful works', 'phat!', 'phat! company', 'kadokawa', 'spiritale', 'goodsmile racing', 'グッドスマイルカンパニー')
# 굿스마일 공식 페이지에 올라온 다른 제조사 상품도 받되, 성인 지향 라인과 노출 강조 표기는 뺀다
BLOCK_MAKERS = ('freeing', 'native', 'binding', 'rocket boy', 'skytube', 'hotvenus',
                # 사진 사용을 막은 제조사
                'kotobukiya', 'furyu', 'f:nex', 'prime 1 studio', 'alter')
BLOCK_WORDS = re.compile(r'bunny|swimsuit|swimwear|lingerie|bikini|negligee|restrained|bath ?towel|nude|cast ?off|b-style', re.I)
# 제조사 범위 밖이지만 사진과 상품명을 확인하고 하나씩 고른 상품 (data/scale_add.json). 제외 제조사는 그대로 막고, 제외 낱말(바니 등)은 여기 적힌 번호만 넘긴다
try:
    ADD = set(json.load(open(os.path.join(ROOT, 'data', 'scale_add.json')))['ids'])
except Exception:
    ADD = set()
CATS = {'scale figure': 'scale', 'nendoroid': 'nendo', 'figma': 'figma'}


def jsonld(h):
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except Exception:
        return {}


def parse(pid, url, h):
    t = text_of(h)
    ld = jsonld(h)
    name = html.unescape(ld.get('name') or meta(h, 'og:title')).split('｜')[0].split(' | ')[0].strip()
    brand = html.unescape(ld.get('brand') or '')
    if isinstance(ld.get('brand'), dict):
        brand = ld['brand'].get('name', '')
    if re.search(r'\b(18\+|R-?18|adults only|Adult Product|age verification)\b', t, re.I):
        return {'ok': False, 'why': 'adult', 'name': name}
    if brand.lower() in BLOCK_MAKERS or (BLOCK_WORDS.search(name) and pid not in ADD):
        return {'ok': False, 'why': 'excluded', 'name': name, 'maker': brand}
    if brand.lower() not in SAFE_MAKERS and pid not in ADD:
        return {'ok': False, 'why': 'maker-out-of-scope', 'name': name, 'maker': brand}
    cat = (ld.get('category') or '').lower()
    dl = re.search(r'"item_category2":"([^"]+)"', h)
    cat2 = (dl.group(1).lower() if dl else '')
    typ = CATS.get(cat) or CATS.get(cat2)
    n = name.lower()
    if not typ:
        if n.startswith('nendoroid'):
            typ = 'nendo'
        elif n.startswith('figma'):
            typ = 'figma'
    if typ in ('nendo', 'figma') and re.search(r'doll|more|surprise|plus:|face plate|parts|swacchao|figmaplus', n):
        typ = None
    spec = field(t, 'Specifications')
    if typ == 'scale' and not re.search(r'painted', spec, re.I):
        typ = None   # 무도색 조립 키트 제외
    if not typ and pid in ADD and re.search(r'painted', spec, re.I) and re.search(r'1/\d+(?:\.\d+)?\s*scale', spec, re.I):
        typ = 'scale'   # 공식 분류가 그냥 Figure 인 도색 완성품
    if not typ:
        return {'ok': False, 'why': 'out-of-scope', 'name': name, 'cat': cat or cat2}
    line = {'figma': 'figma', 'nendo': 'Nendoroid'}.get(typ, '')
    if typ == 'scale':
        m = re.search(r'1/(\d+(?:\.\d+)?)\s*scale', spec, re.I)
        line = f'1/{m.group(1)} scale' if m else 'Scale figure'
    num = re.search(r'"item_name":"[^"]*","item_brand"', h)
    price = 0
    pm = re.search(r'"price"\s*:\s*"?(\d{3,7})', h)
    if pm:
        price = int(pm.group(1))
    hm = re.search(r'(?:Approximately|Approx\.)\s*(\d{2,4})\s*mm', spec)
    img = ld.get('image') or meta(h, 'og:image')
    if isinstance(img, list):
        img = img[0] if img else ''
    if img.startswith('/'):
        img = SITE + img
    dd = re.search(r'"reservation_deadline":"(\d{4}-\d{2}-\d{2})', h)
    imgs = []
    cands = re.findall(r'allMediaItems\s*=\s*(\[.*?\]);', h, re.S)
    if cands:
        try:
            for m in json.loads(max(cands, key=len)):
                if m.get('type') == 'image' and m.get('url'):
                    u2 = m['url'].replace('\\/', '/')
                    imgs.append(SITE + u2 if u2.startswith('/') else u2)
        except Exception:
            pass
    imgs = list(dict.fromkeys(imgs))[:12]
    return {
        'ok': bool(name), 'url': url.split('?')[0], 'name': name, 'type': typ, 'line': line,
        'series': field(t, 'Series'), 'maker': brand, 'sculptor': field(t, 'Sculptor'), 'paint': field(t, 'Paintwork'),
        'price': price, 'height': f'약 {hm.group(1)}mm' if hm else '', 'releases': releases(t, h), 'rel_checked': datetime.now().strftime('%Y-%m-%d'),
        'deadline': dd.group(1) if dd else '', 'image': img, 'images': imgs,
    }


def main():
    st = load_state()
    rp, maps = robots()
    if rp is None:
        log('robots.txt 를 확인할 수 없어 이번 실행은 아무것도 가져오지 않습니다.')
        st['runs'].append({'at': datetime.now(timezone.utc).isoformat(), 'fetched': 0, 'note': 'robots unavailable'})
        json.dump(st, open(OUT, 'w'), ensure_ascii=False, indent=1)
        return
    urls = sitemap_products(rp, maps)
    log('sitemap 상품 주소', len(urls))
    # 링크 따라가기: 공식 첫 화면·목록 페이지와 이미 아는 상품 페이지에 걸린 상품 링크를 모은다
    frontier = set(st.get('frontier', []))
    try:
        cur = json.load(open(os.path.join(ROOT, 'data', 'products.json')))
        frontier |= {m.group(1) for x in cur for m in [LINK_RE.search(x.get('u', ''))] if m}
    except Exception:
        pass
    scale_ids = set(st.get('scale_hint', []))
    pick_ids = []
    redo = [k for k, v in st['items'].items() if v.get('why') == 'maker-out-of-scope' and ((v.get('maker') or '').lower() in SAFE_MAKERS or k in ADD)]
    for k in redo:
        v = st['items'].pop(k)
        frontier.add(k)
        if 'scale' in (v.get('name') or '').lower():
            scale_ids.add(k)
    log('범위 확대로 다시 볼 상품', len(redo))
    # 공식 목록에서 고른 스케일 상품(판매 중·예약)을 먼저 받는다
    try:
        pk = json.load(open(os.path.join(ROOT, 'data', 'scale_picks.json')))
        ids = [i for k in ('in_stock', 'preorder', 'dated') for i in pk.get(k, [])]
        ids += sorted(ADD - set(ids))
        pick_ids = ids
        frontier |= set(ids)
        scale_ids |= set(ids)
        log('고른 스케일 상품', len(ids), '중 새것', len([i for i in ids if i not in st['items']]))
    except Exception as e:
        log('고른 스케일 상품 읽기 실패', e)
    for sd in SEEDS:
        if not rp.can_fetch(UA, sd):
            continue
        try:
            h = get(sd)
            frontier |= set(LINK_RE.findall(h))
            scale_ids |= set(SCALE_RE.findall(h))
            log('seed', sd, '상품 링크', len(set(LINK_RE.findall(h))))
        except Exception as e:
            log('seed 실패', sd, e)
        time.sleep(DELAY)
    urls = list(dict.fromkeys(urls + [f'{SITE}/en/product/{p}' for p in frontier]))
    todo = [u for u in urls if PRODUCT_RE.match(u).group(1) not in st['items']]
    # 스케일 피규어로 보이는 링크(주소에 Scale)를 먼저, 그다음 최신 번호부터
    todo.sort(key=lambda u: (PRODUCT_RE.match(u).group(1) not in scale_ids, -int(PRODUCT_RE.match(u).group(1))))
    # 이미 모은 상품 중 발매 예정인 것은 조금씩 다시 확인 (발매월·가격 변경 반영)
    now = datetime.now().strftime('%Y-%m')
    day = datetime.now().strftime('%Y-%m-%d')
    recheck = [v['url'] for v in st['items'].values() if v.get('ok') and ((v.get('releases') and v['releases'][-1][0] >= now) or v.get('deadline', '') >= day)]
    recheck.sort(key=lambda u: st['items'][PRODUCT_RE.match(u).group(1)].get('fetched', ''))
    # 갤러리용 사진 목록이 없는 기존 상품을 먼저 다시 가져온다 (검수 상품 포함)
    cur_ids = set()
    try:
        cur_ids = {m.group(1) for x in json.load(open(os.path.join(ROOT, 'data', 'products.json'))) for m in [PRODUCT_RE.match(x.get('u', ''))] if m}
    except Exception:
        pass
    need = [f'{SITE}/en/product/{k}' for k, v in st['items'].items() if (v.get('ok') or k in cur_ids) and 'images' not in v]
    need += [f'{SITE}/en/product/{k}' for k in cur_ids if k not in st['items']]
    need = list(dict.fromkeys(need))
    norel = [f'{SITE}/en/product/{k}' for k, v in sorted(st['items'].items(), key=lambda kv: kv[1].get('fetched', '')) if v.get('ok') and not v.get('releases') and not v.get('rel_checked')]
    need += [u for u in norel if u not in need]
    todo = [u for u in todo if u not in need]
    # 발매월 목록에 새로 나온 앞으로의 상품을 그다음으로 (발매가 가까운 달부터)
    fresh = []
    try:
        mo = json.load(open(os.path.join(ROOT, 'data', 'months.json')))
        for m in sorted(mo['months']):
            if m >= now:
                fresh += [i for i in mo['months'][m] if i in mo['items'] and i not in st['items'] and not BLOCK_WORDS.search(mo['items'][i]['n'])
                          and (mo['items'][i].get('mk') or SAFE_MAKERS[0]).lower() in SAFE_MAKERS
                          and not re.search(r'nendoroid (doll|more|surprise|plus)|figmaplus|face ?plate|parts (set|case)', mo['items'][i]['n'], re.I)]
        fresh = sorted(dict.fromkeys(fresh), key=lambda i: mo['items'][i]['t'] != 'scale')   # 스케일 먼저, 그 안에서는 가까운 달부터
        log('발매월 목록의 새 상품', len(fresh))
    except Exception as e:
        log('발매월 목록 없음', e)
    # 고른 스케일 상품을 가장 먼저
    first = [f'{SITE}/en/product/{i}' for i in dict.fromkeys(pick_ids) if i not in st['items']]
    need = [u for u in need if u not in first]
    todo = [u for u in todo if u not in first]
    first += [f'{SITE}/en/product/{i}' for i in fresh if f'{SITE}/en/product/{i}' not in first]
    need = [u for u in need if u not in first]
    todo = [u for u in todo if u not in first]
    need = first + need
    # 네 칸 중 한 칸은 늘 다시 확인에 쓴다. 대기열이 길어도 가격과 예약 마감일이 묵지 않게 한다
    RE = min(len(recheck), MAX_PAGES // 4)
    new = MAX_PAGES - RE
    plan = need[:new] + todo[:max(0, new - len(need))] + recheck[:RE]
    plan = list(dict.fromkeys(plan))
    n = 0
    for u in plan:
        if not rp.can_fetch(UA, u):
            continue
        pid = PRODUCT_RE.match(u).group(1)
        try:
            h = get(u)
        except Exception as e:
            log('실패', u, e)
            time.sleep(DELAY)
            continue
        found = set(LINK_RE.findall(h)) - {pid}
        scale_ids |= set(SCALE_RE.findall(h))
        frontier |= found
        it = parse(pid, u, h)
        it['fetched'] = datetime.now(timezone.utc).isoformat()
        st['items'][pid] = it
        n += 1
        log(pid, 'ok' if it.get('ok') else it.get('why'), it.get('name', '')[:60])
        time.sleep(DELAY)
    st['scale_hint'] = sorted(scale_ids - set(st['items']), key=int, reverse=True)[:2000]
    st['frontier'] = sorted(frontier - set(st['items']), key=int, reverse=True)[:5000]
    st['runs'].append({'at': datetime.now(timezone.utc).isoformat(), 'known': len(urls), 'fetched': n, 'frontier': len(st['frontier']),
                       'ok': sum(1 for v in st['items'].values() if v.get('ok'))})
    st['runs'] = st['runs'][-30:]
    json.dump(st, open(OUT, 'w'), ensure_ascii=False, indent=1)
    log('완료', st['runs'][-1])


if __name__ == '__main__':
    main()
