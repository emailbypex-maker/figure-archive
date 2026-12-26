"""판매처마다 robots.txt, 이용약관, 검색 화면 한 장만 읽어 가격을 자동으로 읽어도 되는지 확인한다 (한 번만 실행)"""
import re,html,time,urllib.request,urllib.parse,urllib.robotparser
UA='FigureArchiveBot/0.1 (+https://emailbypex-maker.github.io/figure-archive/)'
S={'매니아하우스':'https://www.maniahouse.co.kr','히어로타임':'https://www.herotime.co.kr','호비랜드푸치':'https://www.hobbylandpuch.com','피규어프레소':'https://www.figurepresso.com',
'코믹스아트':'https://comics-art.co.kr','따빼몰':'https://www.ttabbaemall.com','하비팩토리':'http://www.hobbyfactory.kr','건담붐':'https://gundamboom.com','조이하비':'https://www.joyhobby.co.kr'}
def get(u):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':UA,'Accept-Language':'ko-KR,ko;q=0.9'}),timeout=30)
    b=r.read(); 
    t=b.decode('utf-8','replace')
    if t.count('\ufffd')>50: t=b.decode('cp949','replace')
    return t,r.geturl()
txt=lambda p: re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'(?s)<(script|style).*?</\1>',' ',p))))
for n,b in S.items():
    print('=====',n,b,flush=True)
    try: rb,_=get(b+'/robots.txt')
    except Exception as x: print('robots 실패 → 건너뜀',x); continue
    print(rb[:2500]); rp=urllib.robotparser.RobotFileParser(); rp.parse(rb.splitlines())
    time.sleep(10)
    paths=['/','/product/search.html?keyword='+urllib.parse.quote('넨도로이드 미쿠'),'/member/agreement.html']
    for p in paths:
        if not rp.can_fetch(UA,b+p): print('-- robots가 막음',p); continue
        try: pg,fin=get(b+p)
        except Exception as x: print('-- 실패',p,x); time.sleep(10); continue
        print('--',p,len(pg),fin)
        if 'challenge' in fin or 'cafe24.com/challenge' in pg[:3000]: print('봇 확인 화면 → 중단'); break
        if p=='/': print('TITLE',txt(pg)[:200]); print('LINKS',sorted(set(re.findall(r'href="([^"]*(?:agree|search|terms|robot)[^"]*)"',pg)))[:15])
        elif 'search' in p:
            i=[m.start() for m in re.finditer(r'(?:prdList|anchorBoxId)',pg)]
            print('HTML',pg[i[1] if len(i)>1 else 0:][:6500] if i else pg[:200]); print('META',re.findall(r'<meta[^>]*robots[^>]*>',pg))
        else:
            t=txt(pg)
            for m in re.finditer(r'자동화|로봇|크롤|스크래|수집 ?프로그램|무단|복제|영리|링크|저작권',t): print('  약관:',t[max(0,m.start()-120):m.end()+160])
        time.sleep(10)
