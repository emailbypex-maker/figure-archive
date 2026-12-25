"""굿스마일 공식 출하 일정표(/en/releaseinfo) 한 쪽을 읽어 상품별 출하일을 data/ship.json 에 저장한다.

- 하루 한 번, 요청은 robots.txt 와 일정표 두 번뿐이다. 상품 번호와 날짜만 남기고 원본은 버린다.
- 일정표에서 사라진 지난 출하일은 기록으로 남긴다. 앞으로의 출하일은 일정표에 있는 값만 믿는다(연기 반영).
- 일정표가 비어 있거나 읽지 못하면 지난번 값을 그대로 둔다.
"""
import datetime, json, os, re, sys, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import robots, get, UA, SITE, ROOT, log

OUT = os.path.join(ROOT, 'data', 'ship.json')
MON = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}


def parse(h, months):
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
    new = parse(get(SITE + '/en/releaseinfo'), months)
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    log('출하일 상품', len(new))
    if len(new) < 20:
        log('읽은 양이 너무 적어 지난번 값을 유지합니다.')
        return
    res = {k: list(v) for k, v in new.items()}
    for k, v in old['items'].items():
        for d in v:
            if d < today and d not in res.setdefault(k, []):
                res[k].append(d)
    res = {k: sorted(v) for k, v in sorted(res.items()) if v}
    json.dump({'checked': today, 'items': res}, open(OUT, 'w'), ensure_ascii=False, indent=0)


if __name__ == '__main__':
    main()
