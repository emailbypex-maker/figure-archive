"""굿스마일 공식 사이트의 '발매월' 검색 목록을 달별로 읽어 data/months.json 에 저장한다.

상품 페이지에는 발매월이 없고 이 목록에만 있어서, 달마다 목록을 열어 상품 번호와 이름만 적는다.
목록은 화면에서 그려지므로 브라우저(playwright)로 연다. 이미지는 받지 않는다.
- robots.txt 가 막은 경로면 아무것도 하지 않는다. 요청 사이 DELAY 초를 쉰다.
- 목록이 끝까지 안 열린 달은 버리고 지난번 값을 남긴다 (일부만 읽고 발매월을 지우는 일을 막기 위해).
"""
import datetime, json, os, re, sys, time
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import robots, UA, SITE, ROOT, log

OUT = os.path.join(ROOT, 'data', 'months.json')
DELAY = float(os.environ.get('MONTH_DELAY', '5'))
BACK = int(os.environ.get('MONTHS_BACK') or 2)
AHEAD = int(os.environ.get('MONTHS_AHEAD') or 14)
KINDS = {'all': '', 'scale': '&search_category=1-1'}   # 전체 목록 한 번, 스케일 분류 한 번
READ = '''() => [...document.querySelectorAll('main a[href*="/en/product/"]')].map(a => [
  a.getAttribute('href').match(/product\\/(\\d+)/)[1],
  (a.querySelector('h2')?.textContent || '').trim(),
  /Rerelease/.test([...a.querySelectorAll('li')].map(l => l.textContent).join(' ')),
  [...a.querySelectorAll('img[alt]')].map(i => i.alt.trim()).filter(Boolean).join('|')])'''


def shift(d, n):
    k = d.year * 12 + d.month - 1 + n
    return f'{k // 12}-{k % 12 + 1:02d}'


PART = {}   # 끝까지 안 열린 달에서 읽은 만큼


def read_month(page, m, extra):
    page.goto(f'{SITE}/en/search?release_date_from={m}&release_date_to={m}{extra}', wait_until='domcontentloaded', timeout=60000)
    page.wait_for_function("() => /\\d+\\s*Search Results/.test(document.querySelector('main')?.innerText || '')", timeout=40000)
    total = int(re.search(r'([\d,]+)\s*Search Results', page.inner_text('main')).group(1).replace(',', ''))
    rows = {}
    for _ in range(12):
        page.wait_for_timeout(1500)
        rows = {r[0]: r for r in page.evaluate(READ)}
        if len(rows) >= total:
            break
        btn = page.get_by_role('button', name='See more')
        if not btn.count():
            break
        if btn.first.is_enabled():   # 불러오는 동안에는 잠겨 있으니 다음 차례에 다시 본다
            btn.first.click()
        time.sleep(DELAY)
    log(m, extra or '전체', f'{len(rows)}/{total}')
    if len(rows) >= total:
        return rows
    PART.setdefault(m, {}).update(rows)
    return None


def main():
    rp, _ = robots()
    if rp is None or not rp.can_fetch(UA, SITE + '/en/search'):
        log('검색 목록을 읽을 수 없어 끝냅니다.')
        return
    try:
        S = json.load(open(OUT))
    except Exception:
        S = {'months': {}, 'items': {}}
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_context(user_agent=UA, locale='en-US').new_page()
        page.route('**/*', lambda r: r.abort() if r.request.resource_type in ('image', 'media', 'font') else r.continue_())
        # 두 달보다 오래된 달은 바뀌지 않으므로 아직 못 읽은 달만 읽는다
        plan = [m for n in range(-BACK, AHEAD + 1) for m in [shift(today, n)] if n >= -2 or m not in S['months']]
        for m in plan:
            got = {}
            for k, extra in KINDS.items():
                for _ in range(3):   # 중간에 멈춘 달은 두 번까지 다시 연다
                    try:
                        got[k] = read_month(page, m, extra)
                    except Exception as ex:
                        log('실패', m, k, str(ex)[:120])
                        got[k] = None
                    time.sleep(DELAY)
                    if got[k] is not None:
                        break
            if got['all'] is None or got['scale'] is None:
                # 일부만 읽은 달: 있는 상품의 발매월만 더하고, 다 읽은 달로 치지 않는다
                got = {'all': {**PART.get(m, {}), **(got['all'] or {}), **(got['scale'] or {})}, 'scale': got['scale'] or {}}
                if m not in S['months']:
                    S.setdefault('partial', {})[m] = sorted(got['all'], key=int)
            else:
                S['months'][m] = sorted(got['all'], key=int)
                S.get('partial', {}).pop(m, None)
            for i, name, re_, mk in got['all'].values():
                t = 'scale' if i in got['scale'] else 'nendo' if name.lower().startswith('nendoroid ') else 'figma' if name.lower().startswith('figma ') else ''
                if t:
                    S['items'][i] = {'n': name, 't': t, **({'re': 1} if re_ else {}), **({'mk': mk} if mk else {})}
        b.close()
    S['checked'] = today.isoformat()
    json.dump(S, open(OUT, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    log('저장', len(S['months']), '달', len(S['items']), '상품')


if __name__ == '__main__':
    main()
