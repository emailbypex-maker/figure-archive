"""판매처 검색어 고르기 (build.py와 shops.py가 함께 씀)"""
import json, os, re
P=lambda *a: os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),*a)
GEN={'피규어','스케일','1/7','1/6','1/8','Ver.','ver.','2.0','3.0','완성품','넨도로이드','figma','[Basic]','Basic'}
try: SQ=json.load(open(P('data','search_ko.json')))
except Exception: SQ={}
def kq(x):
    if SQ.get(x['id']): return SQ[x['id']]
    hg=lambda t: re.search('[가-힣]',t or '')
    c=x.get('c') or ''
    if hg(c):
        w=[t for t in re.split(r'\s+',re.sub(r'\(.*?\)','',c)) if t and t not in GEN]
        if w and w[-1] not in ('미쿠','하츠네'): return w[-1]
    n=re.sub(r'\[.*?\]|\(.*?\)','',x['n'])
    head,_,tail=n.partition(':')
    w=[t.strip('~!') for t in head.split() if t.strip('~!') and t not in GEN]
    if w and w[-1] in ('미쿠','하츠네') and tail.strip():
        t=[v for v in tail.split() if v not in GEN]
        if t: return t[0]
    return w[-1] if w else x['n']
