"""굿스마일 일본어 공식 목록에서 발매월과 '再販(재판) 몇 번째' 표시를 읽어 data/reissue.json 에 저장한다.

- 일본어 목록은 재판을 再販, 二次再販, 三次再販처럼 몇 번째인지까지 적는다. 영어 목록에는 재판 여부만 있다.
- 목록에는 상품마다 가장 최근(또는 다음) 발매월 하나만 나온다. 값이 바뀌면 예전 달을 h 에 남겨 기록을 쌓는다.
- 매주 두 달 전부터 앞으로의 달만 읽는다. FROM=2006-01 처럼 주면 그 달부터 모두 읽는다.
- robots.txt 가 막은 경로면 아무것도 하지 않고, 요청 사이 DELAY 초를 쉰다. 상품 번호, 달, 재판 횟수만 남긴다.
"""
import datetime, html, json, os, re, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import robots, get, UA, SITE, ROOT, log

OUT = os.path.join(ROOT, 'data', 'reissue.json')
DELAY = float(os.environ.get('REISSUE_DELAY', '3'))
AHEAD = 18
PER = 60
KAN = {c: i for i, c in enumerate('一二三四五六七八九', 1)}


def nth(label):
    """'二次再販 特典付き' → 2, '再販' → 1, 재판 표시가 없으면 0"""
    m = re.search(r'([一二三四五六七八九]|[0-9０-９]+)次再販', label)
    if m:
        return KAN.get(m[1]) or int(m[1])
    return 1 if '再販' in label else 0


def rows(h):
    out = {}
    for b in h.split('<div class="p-product-list__item">')[1:]:
        i = re.search(r'/product/(\d+)', b)
        l = re.search(r'(?s)<ul class="b-product-item__label">(.*?)</ul>', b)
        if i:
            out[i[1]] = nth(html.unescape(re.sub(r'<[^>]+>', ' ', l[1]))) if l else 0
    return out


def month(m):
    """그달의 상품 전부. 중간에 실패하면 None 을 돌려 지난번 값을 남긴다"""
    got, off = {}, 0
    while True:
        f = json.dumps({'search_category': [], 'release_date_from': m, 'release_date_to': m})
        u = f'{SITE}/ja/search/list?filter={urllib.parse.quote(f)}&orderBy=1&limit={PER}&offset={off}&couponId=null&searchIndex=1'
        for t in range(3):
            try:
                h = get(u)
                break
            except Exception as e:
                log('실패', m, off, e)
                time.sleep(DELAY * 3)
        else:
            return None
        time.sleep(DELAY)
        r = rows(h)
        new = set(r) - set(got)
        got.update(r)
        if len(r) < PER or not new:
            return got
        off += PER


def merge(S, m, got):
    """한 달치를 반영한다. 발매월이 뒤로 가고 재판 횟수가 늘었을 때만 예전 달을 지난 발매로 남긴다(횟수가 같으면 연기)"""
    for i, n in got.items():
        o = S.get(i)
        v = {'m': m, **({'n': n} if n else {})}
        if o:
            h = list(o.get('h', []))
            if n > o.get('n', 0) and o['m'] < m:
                h.append(o['m'])
            if h:
                v['h'] = sorted(set(h))
        S[i] = v


def main():
    rp, _ = robots()
    if rp is None or not rp.can_fetch(UA, SITE + '/ja/search/list'):
        log('일본어 목록을 읽을 수 없어 끝냅니다.')
        return
    try:
        S = json.load(open(OUT))
    except Exception:
        S = {'items': {}}
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()
    k0 = today.year * 12 + today.month - 1
    a = os.environ.get('FROM')
    k = int(a[:4]) * 12 + int(a[5:7]) - 1 if a else k0 - 2
    while k <= k0 + AHEAD:
        m = f'{k // 12}-{k % 12 + 1:02d}'
        got = month(m)
        log(m, '실패' if got is None else len(got))
        if got:
            merge(S['items'], m, got)
        k += 1
    S['checked'] = today.isoformat()
    json.dump(S, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    log('저장', len(S['items']), '상품, 재판', sum(1 for v in S['items'].values() if v.get('n')))


if __name__ == '__main__':
    main()
