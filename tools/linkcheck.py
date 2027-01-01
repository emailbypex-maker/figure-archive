"""링크 검수: 판매처 첫 화면과 연결된 판매처 상품 페이지가 열리는지 확인해 data/linkcheck.json 에 남긴다.
판매처 상품 짝짓기(shops.py)가 검색 결과에서 최근 FRESH 일 안에 다시 본 상품은 열리는 것이 확인된 셈이라 건너뛰고,
나머지는 확인한 지 오래된 것부터 LIMIT 초 동안만 본다. 못 본 것은 다음 주에 이어서 본다.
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
FRESH,LIMIT,DELAY=14,int(os.environ.get('LINK_LIMIT','1200')),3
today=datetime.date.today()
try: old=json.load(open(P('data','linkcheck.json')))
except Exception: old={}
prev=old.get('links',{})
items=[(f'{n} · {pid}',v['u'],v.get('t','')) for pid,e in SL.items() for n,v in e.items() if not n.startswith('_')]
live={u for _,u in home}|{u for _,u,_ in items}
out={u:{'t':old.get('checked',''),**v} for u,v in prev.items() if u in live}   # 지난 결과를 이어 쓰고, 연결이 풀린 주소는 버린다
fresh=(today-datetime.timedelta(days=FRESH)).isoformat()
todo=[(n,u) for n,u,t_ in items if t_<fresh or out.get(u,{}).get('result')=='dead']   # 사라진 것으로 적힌 주소는 매번 다시 본다
todo.sort(key=lambda v:(out.get(v[1],{}).get('result')!='dead',out.get(v[1],{}).get('t','')))
t0,done=time.time(),0
for n,u in home+todo:
    if time.time()-t0>LIMIT: break
    s=check(u); out[u]={'name':n,'result':s,'t':today.isoformat()}; done+=1; print(s,n,u,flush=True); time.sleep(DELAY)
print('확인',done,'· 최근 검색에서 본 상품',len(items)-len(todo),'· 다음으로 미룸',len(home)+len(todo)-done)
json.dump({'checked':today.isoformat(),'dead':[u for u,v in out.items() if v['result']=='dead'],'links':out},open(P('data','linkcheck.json'),'w'),ensure_ascii=False,indent=1)
