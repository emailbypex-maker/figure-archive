"""굿스마일 공식 출하 일정표(/en/releaseinfo)와 "Release Dates for ..." 공지를 읽어 상품별 출하일을 data/ship.json 에 저장한다.

- 일정표는 출하가 가까워져야 채워지고, 다음 달 날짜는 공지에 먼저 나온다. 그래서 둘을 합친다.
- 하루 한 번, 일정표·공지 목록과 아직 안 읽은 공지 최대 6개만 요청 간격을 두고 연다. 상품 번호와 날짜만 남기고 원본은 버린다.
- 일정표에서 사라진 지난 출하일은 기록으로 남긴다. 앞으로의 출하일은 공식 월별 목록의 발매월과 어긋나면 뺀다(연기 반영).
- 일정표가 비어 있거나 읽지 못하면 지난번 값을 그대로 둔다.
"""
import datetime, json, os, re, sys, time, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import robots, get, UA, SITE, ROOT, DELAY, log

OUT = os.path.join(ROOT, 'data', 'ship.json')
MON = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}


def parse(h, months, pub=None):
    """'Shipping out from the 7th of December 2026' 제목 아래의 상품 링크를 그 날짜로 묶는다"""
    h = re.sub(r'(?is)<(script|style|noscript)[^>]*>.*?</\1>', ' ', h)
    h = re.sub(r'(?i)<a\b[^>]*href="[^"]*/product/(\d+)[^"]*"[^>]*>', r' @@\1@@ ', h)
    t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h)))
    out, day = {}, None
    for m in re.finditer(r'Shipping out from (?:the )?(\d{1,2}) ?(?:st|nd|rd|th)?(?: of)? ([A-Z][a-z]+),? (20\d\d)|(Releasing from)|@@(\d+)@@', t):
        if m[1]:
            mo = MON.get(m[2].lower())
            day = (int(m[3]), mo, int(m[1])) if mo else None
        elif m[4]:
            day = None
        elif day:
            y, mo, d = day
            known = {k for k in (f'{y + n}-{mo:02d}' for n in (-1, 0, 1)) if m[5] in months.get(k, [])}
            if known and f'{y}-{mo:02d}' not in known:   # 공지의 연도 오타: 공식 월별 목록에 있는 해를 따른다
                y = int(sorted(known)[-1][:4])
            elif not known and pub and datetime.date(y, mo, 1) < pub - datetime.timedelta(days=62):   # 목록에 없는 상품은 공지 날짜로 판단
                y += 1
            try:
                v = datetime.date(y, mo, d).isoformat()
            except ValueError:
                continue
            if v not in out.setdefault(m[5], []):
                out[m[5]].append(v)
    return out


def main():
    rp, _ = robots()
    if rp is None or not rp.can_fetch(UA, SITE + '/en/releaseinfo'):
        log('출하 일정표를 읽을 수 없어 끝냅니다.')
        return
    old = json.load(open(OUT)) if os.path.exists(OUT) else {'items': {}}
    months = json.load(open(os.path.join(ROOT, 'data', 'months.json')))['months']
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()
    cal = parse(get(SITE + '/en/releaseinfo'), months)
    log('일정표 상품', len(cal))
    news = {k: v for k, v in old.get('news', {}).items() if v['pub'] >= (today - datetime.timedelta(days=75)).isoformat()}
    ids = []
    for u in ('/en/news', '/en'):
        if not rp.can_fetch(UA, SITE + u):
            continue
        time.sleep(DELAY)
        try:
            h = get(SITE + u)
        except Exception as e:
            log('공지 목록 실패', u, e)
            continue
        for m in re.finditer(r'(?is)<a\b[^>]*href="[^"]*/en/news/(\d+)[^"]*"[^>]*>(.*?)</a>', h):
            if 'Release Dates for' in re.sub(r'<[^>]+>', ' ', m[2]) and m[1] not in ids:
                ids.append(m[1])
    log('출하 공지', ids)
    for n in [n for n in ids if n not in news][:6]:
        if not rp.can_fetch(UA, f'{SITE}/en/news/{n}'):
            continue
        time.sleep(DELAY)
        try:
            h = get(f'{SITE}/en/news/{n}')
        except Exception as e:
            log('공지 실패', n, e)
            continue
        d = re.search(r'\b(20\d\d)\.(\d\d)\.(\d\d)\b', re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', h))
        pub = datetime.date(*map(int, d.groups())) if d else today
        got = parse(h, months, pub)
        log('공지', n, pub, len(got))
        if got:
            news[n] = {'pub': pub.isoformat(), 'items': got}
    if len(cal) < 20 and not news:
        log('읽은 양이 너무 적어 지난번 값을 유지합니다.')
        return
    day, res = today.isoformat(), {k: list(v) for k, v in cal.items()}

    def add(k, d):
        near = [q for q in res.get(k, []) if abs((datetime.date.fromisoformat(q) - datetime.date.fromisoformat(d)).days) < 45]
        if d not in res.get(k, []) and not near:   # 같은 발매의 날짜가 이미 있으면 먼저 넣은(더 최신인) 값을 쓴다
            res.setdefault(k, []).append(d)
    for n in sorted(news, key=int, reverse=True):
        for k, v in news[n]['items'].items():
            for d in v:
                ms = {m for m, i in months.items() if k in i and m >= day[:7]}
                if d < day or not ms or d[:7] in ms:
                    add(k, d)
    for k, v in old['items'].items():
        for d in v:
            if d < day:
                add(k, d)
    res = {k: sorted(v) for k, v in sorted(res.items()) if v}
    json.dump({'checked': day, 'items': res, 'news': news}, open(OUT, 'w'), ensure_ascii=False, indent=0)


if __name__ == '__main__':
    main()
