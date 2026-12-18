"""data/*.json 으로 사이트 파일(index.html, p/*.html, sitemap.xml, robots.txt, privacy.html)을 만든다.
curated(검수된 데이터)가 우선이고, collected(자동 수집)는 curated에 없는 상품만 '원문 정보'로 붙는다."""
import json, html, re, hashlib, os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P=lambda *a: os.path.join(ROOT,*a)
cfg=json.load(open(P('data','site.json')))
W=json.load(open(P('data','works.json')))
D=json.load(open(P('data','products.json')))
COL=json.load(open(P('data','collected.json'))) if os.path.exists(P('data','collected.json')) else {"items":{}}
RATE=cfg['rate_per_100yen']/100
e=html.escape
known={x.get('u','').rstrip('/') for x in D}
KO=json.load(open(P('data','ko.json'))) if os.path.exists(P('data','ko.json')) else {}
SK=json.load(open(P('data','series_ko.json'))) if os.path.exists(P('data','series_ko.json')) else {}
RL=json.load(open(P('data','releases.json'))) if os.path.exists(P('data','releases.json')) else {}
byurl={it.get('url','').rstrip('/'):it for it in COL['items'].values() if it.get('url')}
for x in D:   # 검수 상품에도 공식 사진 목록을 붙인다
    it=byurl.get(x.get('u','').rstrip('/'))
    if it and it.get('images'): x['g']=it['images']
    if it:
        for f,g in (('h','height'),('sc','sculptor'),('pt','paint'),('dl','deadline')):
            if not x.get(f) and it.get(g): x[f]=it[g]
def slug(t): return 's-'+hashlib.md5(t.encode()).hexdigest()[:8]
def color(t): h=int(hashlib.md5(t.encode()).hexdigest()[:6],16); return '#%02x%02x%02x'%(60+h%120,60+(h>>8)%120,60+(h>>16)%120)
for pid,it in sorted(COL['items'].items()):
    if not it.get('ok') or it.get('url','').rstrip('/') in known: continue
    if re.search(r'figmaplus|parts set|base parts|option parts|face plate',it['name'],re.I): continue
    ko=KO.get(pid,{})
    if ko.get('ex'): continue
    ser=it.get('series') or '기타'
    sk=SK.get(ser,{})
    k=sk.get('key') or slug(ser)
    W.setdefault(k,{'n':sk.get('n',ser),'s':'원작','c':color(ser),'k':ser})
    x={'id':'g'+pid,'w':k,'n':ko.get('n',it['name']),'o':it['name'],'c':ko.get('c',it.get('character','')),'mk':it.get('maker') or 'Good Smile Company',
       't':it['type'],'ln':it.get('line',''),'y':it.get('price') or 0,'r':RL.get(pid) or it.get('releases',[]),'u':it['url'],'k':'','raw':True}
    for a,b in (('img','image'),('h','height'),('sc','sculptor'),('pt','paint')):
        if it.get(b): x[a]=it[b]
    if it.get('tax'): x['tx']=it['tax']
    if it.get('deadline'): x['dl']=it['deadline']
    if it.get('images'): x['g']=it['images']
    D.append(x)
t=open(P('templates','index.html')).read()
j=lambda o: json.dumps(o,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
t=t.replace('/*RATE*/8.22',str(RATE)).replace('/*W*/{}',j(W)).replace('/*D*/[]',j(D))
t=t.replace('/*RATE_TXT*/',str(cfg['rate_per_100yen'])).replace("/*MAIL_U*/''",j(cfg.get('contact_user',''))).replace("/*MAIL_H*/''",j(cfg.get('contact_host','')))
open(P('index.html'),'w').write(t)
shops=re.findall(r"\['([^']+)','(https?://[^']+)','([^']+)','([^']*)'\]",t)
def won(y): return f"{round(y*RATE/100)*100:,}원"
def fmk(v): y,m=v.split('-'); return f"{y}년 {int(m)}월"
os.makedirs(P('p'),exist_ok=True)
for f in os.listdir(P('p')): os.remove(P('p',f))
CSS=open(P('templates','product.css')).read()
for x in D:
    w=W[x['w']]
    price=f"{won(x['y'])} <small>(예상 원화 · 정가 ¥{x['y']:,}{' '+x['tx'] if x.get('tx') else ''})</small>" if x.get('y') else '가격 미정'
    rel=''.join(f"<li><b>{e(r[1])}</b> {e(fmk(r[0]))}</li>" for r in x['r']) or '<li>발매월 미확인</li>'
    feat=''.join(f"<li>{e(s)}</li>" for s in x.get('f',[]))
    shop=''.join(f'<a href="{e(u)}" rel="noopener">{e(n)}</a>' for n,u,c,_ in shops if c!='경품 중심')
    desc=f"{x['n']} — {w['n']} {x['ln']}. "+(f"예상가 {won(x['y'])}. " if x.get('y') else '')+(f"발매 {fmk(x['r'][-1][0])}." if x['r'] else '')
    rows=[('원작',w['n']),('캐릭터',x.get('c') or '미확인'),('라인업',x['ln']),('크기',x.get('h','미확인')),('원형',x.get('sc','미확인')),('채색',x.get('pt','미확인')),('제조사',x['mk'])]+([('예약 마감',x['dl'])] if x.get('dl') else [])
    img=f'<img class="ph" id="mainimg" src="{e(x["img"])}" alt="{e(x["n"])}" referrerpolicy="no-referrer" onload="this.classList.add(this.naturalWidth>this.naturalHeight*1.2?\'wide\':\'tall\')">' if x.get('img') else ''
    gal=''.join(f'<button data-g="{e(u)}" aria-label="사진 {i+1}"><img src="{e(u)}" alt="{e(x["n"])} 사진 {i+1}" loading="lazy" referrerpolicy="no-referrer"></button>' for i,u in enumerate(x.get('g',[]))) if len(x.get('g',[]))>1 else ''
    note='<p class="f">이 상품은 제조사 페이지에서 자동으로 가져온 원문 정보이며 아직 한국어로 검수되지 않았습니다.</p>' if x.get('raw') else ''
    page=f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(x['n'])} | 피규어 기록소</title><meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(x['n'])}"><meta property="og:description" content="{e(desc)}">{f'<meta property="og:image" content="{e(x["img"])}">' if x.get('img') else ''}
<link rel="canonical" href="{cfg['base']}/p/{x['id']}.html">
<link href="https://fonts.googleapis.com/css2?family=Gothic+A1:wght@400;700;800&display=swap" rel="stylesheet"><style>{CSS}</style></head><body>
<header class="hd"><div class="w"><a href="../index.html">← 피규어 기록소</a></div></header>
<main class="w g"><div><div class="im">{img}</div>{f'<div class="gal" id="gal">{gal}</div><p class="f">사진 출처: 제조사 공식 페이지</p>' if gal else ''}</div>
<div><small>{e(w['n'])} · {e(x['ln'])}</small><h1>{e(x['n'])}</h1><p class="o">{e(x['o'])}</p>{note}<div class="p">{price}</div>
<dl>{''.join(f'<dt>{a}</dt><dd>{e(str(b))}</dd>' for a,b in rows)}</dl>
{'<h2>구성과 특징</h2><ul>'+feat+'</ul>' if feat else ''}<h2>발매 이력</h2><ul>{rel}</ul>
<h2>국내 구매처</h2><div class="sh">{shop}</div>
<p class="f">원화는 100엔당 {cfg['rate_per_100yen']}원 단순 환산 참고값이며 실제 판매가와 다릅니다. 이미지와 캐릭터의 권리는 제조사와 권리자에게 있습니다. 판매처 링크는 대가를 받지 않는 일반 링크입니다. <a href="{e(x['u'])}" rel="noopener">제조사 공식 정보</a> · <a href="../privacy.html">개인정보처리방침</a></p></div></main><script>{{const g=document.getElementById('gal'),m=document.getElementById('mainimg');if(g&&m)g.onclick=ev=>{{const b=ev.target.closest('[data-g]');if(b){{m.classList.remove('wide','tall');m.src=b.dataset.g}}}}}}</script></body></html>'''
    open(P('p',f"{x['id']}.html"),'w').write(page)
urls=[cfg['base']+'/']+[f"{cfg['base']}/p/{x['id']}.html" for x in D]
open(P('sitemap.xml'),'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join(f'  <url><loc>{u}</loc></url>\n' for u in urls)+'</urlset>\n')
open(P('robots.txt'),'w').write(f"User-agent: *\nAllow: /\nSitemap: {cfg['base']}/sitemap.xml\n")
pv=open(P('templates','privacy.html')).read().replace('{MAIL}',f"{cfg['contact_user']}@{cfg['contact_host']}")
open(P('privacy.html'),'w').write(pv)
print(f"built: {len(D)} products ({sum(1 for x in D if x.get('raw'))} raw), {len(W)} works")
