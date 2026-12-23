"""링크 검수: 판매처 첫 화면과 연결된 판매처 상품 페이지가 열리는지 확인해 data/linkcheck.json 에 남긴다.
없는 페이지(404·410)로 확인된 것만 dead 에 넣고 화면에서 뺀다. 접속 거부·봇 확인은 '확인 못 함'으로만 적고 우회하지 않는다."""
import json, os, re, time, datetime, urllib.request, urllib.error
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P=lambda *a: os.path.join(R,*a)
UA='FigureArchiveBot/0.1 (+'+json.load(open(P('data','site.json')))['base']+'/)'
def check(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':UA,'Accept-Language':'ko-KR,ko;q=0.9'}),timeout=25) as r:
            head=r.read(4000).decode('utf-8','replace')
            return 'unknown:봇 확인 화면' if 'challenge' in r.geturl() else ('ok' if head.strip() else 'unknown:빈 화면')
    except urllib.error.HTTPError as e: return 'dead' if e.code in (404,410) else f'unknown:{e.code}'
    except Exception as e: return 'unknown:'+type(e).__name__
t=open(P('templates','index.html'),encoding='utf-8').read()
home=[(n,u) for n,u in re.findall(r"^ \['([^']+)','(https?://[^']+)','[^']+','[^']*'\]",t,re.M)]
SL=json.load(open(P('data','shoplinks.json')))
urls=home+[(f'{n} · {pid}',v['u']) for pid,e in SL.items() for n,v in e.items() if not n.startswith('_')]
out={}
for n,u in urls:
    s=check(u); out[u]={'name':n,'result':s}; print(s,n,u,flush=True); time.sleep(3)
json.dump({'checked':datetime.date.today().isoformat(),'dead':[u for u,v in out.items() if v['result']=='dead'],'links':out},open(P('data','linkcheck.json'),'w'),ensure_ascii=False,indent=1)
