import sys,re,time,collections,threading,urllib.parse
sys.path.insert(0,'tools')
import shops as S
R={}
def run(n,b):
    o=R[n]=[]; rp=S.robots(b); ic=collections.Counter(); time.sleep(10)
    for q in ('넨도로이드 미쿠','아카이브','우마무스메','벽람'):
        u=b+'/product/search.html?keyword='+urllib.parse.quote(q)
        if not rp.can_fetch(S.UA,u): o.append('막힘'); return
        pg,f=S.get(u); r=dict(S.results(b,pg)); p=S.prices(pg)
        o.append(f'## {q} 이름 {len(r)} 가격칸 {len(p)} 가격없음 {[k for k,v in p.items() if not v[0]]} 품절 {sum(v[1] for v in p.values())}')
        for k,v in list(p.items())[:14]: o.append(f'{k} {v} {r.get(k)}')
        for x in re.split(r'(?=<li[^>]+id="anchorBoxId_)',re.sub(r'<!--.*?-->','',pg,flags=re.S))[1:]:
            x=x[:9000]
            for im in set(re.findall(r'<img[^>]+src="([^"]*(?:upload|ico|skin)[^"]*)"[^>]*',x)): ic[im]+=1
            no=re.search(r'_(\d+)',x[:200])
            if '품절' in x and ic['품절글자']<2: ic['품절글자']+=1; o.append('품절 예: '+re.sub(r'\s+',' ',x)[:3000])
            if re.search('할인판매가',x) and ic['할인글자']<2: ic['할인글자']+=1; i=x.index('할인판매가'); o.append('할인 예: '+re.sub(r'\s+',' ',x[max(0,i-500):i+400]))
        time.sleep(10)
    o.append(str(ic.most_common(25)))
T=[threading.Thread(target=run,args=a) for a in S.SHOPS.items() if a[0]!='피규어프레소']
[t.start() for t in T];[t.join() for t in T]
for n,o in R.items(): print('=====',n); print('\n'.join(o))
