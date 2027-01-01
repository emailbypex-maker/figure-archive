"""데이터로 보는 피규어(stats/index.html). build.py가 상품 목록을 다 만든 뒤 불러 쓰므로 수집 때마다 저절로 바뀐다.
문장 속 숫자와 이름은 모두 여기서 계산한다. 손으로 적은 결론을 넣지 않는다(데이터가 바뀌면 틀린 말이 된다).
표본이 MIN개보다 적은 묶음은 보여 주지 않고, FEW개보다 적으면 '표본 적음'을 붙인다."""
import collections, html, re, statistics
MIN=10; FEW=20
e=html.escape
ix=lambda m: int(m[:4])*12+int(m[5:7])
mk=lambda i: f'{(i-1)//12}-{(i-1)%12+1:02d}'
def height(x):
    m=re.search(r'(\d{2,4})\s*mm',x.get('h') or ''); return int(m[1])/10 if m else 0
def quart(v):
    """아래 4분의 1, 중간값, 위 4분의 1"""
    return statistics.quantiles(v,n=4,method='inclusive')
def span(n):
    n=round(n); y,m=divmod(n,12); return ' '.join(p for p in (f'{y}년' if y else '',f'{m}개월' if m or not y else '') if p)
CSS='''<style>
.st h2{font-size:20px;line-height:1.4;margin:0 0 4px}.st section{background:var(--sf);border:1px solid var(--line);border-radius:14px;padding:18px 18px 14px;margin-top:16px;scroll-margin-top:12px}.st p{margin:4px 0 0}.st .say{font-size:16px}.st .nt{font-size:13px;color:var(--mut);margin-top:12px}.st h3{font-size:15px;margin:18px 0 0}
.tl{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:16px}.tl a{background:var(--sf);border:1px solid var(--line);border-radius:14px;padding:14px;text-decoration:none;display:grid;align-content:start;gap:2px}.tl a:hover{border-color:var(--pri)}.tl span{font-size:13px;color:var(--mut);line-height:1.45}.tl b{font-size:22px;line-height:1.3}
.rw{list-style:none;margin:12px 0 0;padding:0;display:grid;gap:2px}.rw li{display:grid;grid-template-columns:10.5em minmax(0,1fr) 6.2em;gap:12px;align-items:center;min-height:38px;font-size:14px}.rw .nm{line-height:1.3}.rw .nm small{display:block;color:var(--mut);font-size:12px}.rw .vl{text-align:right;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap;line-height:1.3}.rw .vl small{display:block;color:var(--mut);font-weight:400;font-size:12px}.rw .br{height:16px;display:block}.rw .br i{display:block;height:100%;border-radius:0 4px 4px 0;background:var(--c1)}.rw .rg{height:20px;position:relative;display:block}.rw .rg::before{content:"";position:absolute;inset:50% 0 auto;border-top:1px solid var(--line)}.rw .rg i{position:absolute;top:4px;bottom:4px;border-radius:4px;background:var(--c1);opacity:.6}.rw .rg u{position:absolute;top:50%;width:3px;height:20px;margin:-10px 0 0 -1.5px;border-radius:2px;background:var(--ink)}
.rw .nm a{display:inline-block;padding:6px 0}.rw.wd li{grid-template-columns:10.5em minmax(0,1fr) 9.5em}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 28px}.two .rw li{grid-template-columns:7.2em minmax(0,1fr) 3.4em}
.kv{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;color:var(--mut);margin-top:12px}.kv i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}.kv .d{width:4px;height:16px;border-radius:2px;background:var(--ink);vertical-align:-3px}
.rd{font-size:14px;min-height:1.6em;margin-top:10px!important;font-variant-numeric:tabular-nums}
.co{display:flex;align-items:flex-end;gap:2px;height:210px;margin-top:6px;border-bottom:1px solid var(--line)}.co a{flex:1 1 0;min-width:0;height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:2px;border-radius:4px 4px 0 0}.co a:hover,.co a:focus,.co .on{background:var(--sf2)}.co i{display:block;width:100%;max-width:24px;flex:none}.co i:first-child{border-radius:4px 4px 0 0}.co .now{box-shadow:inset 0 0 0 1px var(--mut)}
.cx{display:flex;gap:2px;font-size:12px;color:var(--mut);margin-top:4px}.cx span{flex:1 1 0;min-width:0;white-space:nowrap;overflow:visible}
.c1{background:var(--c1)}.c2{background:var(--c2)}.c3{background:var(--c3)}.st{--c1:#c68a3e;--c2:#8290dd;--c3:#4fa67f}
.st details{margin-top:12px;font-size:14px}.st summary{cursor:pointer;padding:8px 0;font-weight:700}.st table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}.st th,.st td{text-align:right;padding:7px 6px;border-bottom:1px solid var(--line)}.st th:first-child,.st td:first-child{text-align:left}.st thead th{color:var(--mut);font-weight:700}
@media(max-width:700px){.tl{grid-template-columns:repeat(2,minmax(0,1fr))}.two{grid-template-columns:minmax(0,1fr)}.st section{padding:16px 14px 12px}.rw li{grid-template-columns:7.4em minmax(0,1fr) 3.2em;gap:10px}.rw.wd li{grid-template-columns:7.4em minmax(0,1fr) 6.2em}#korea .rw li{grid-template-columns:6.6em minmax(0,1fr) 6.4em}.two .rw li{grid-template-columns:7.4em minmax(0,1fr) 3.4em}.rw.wd .vl small{font-size:11px}#work .nm small,#chara .nm small{display:none}}
</style>'''
JS='''<script>
(()=>{const c=document.querySelector('.co'),o=document.getElementById('rd');if(!c)return;
const on=a=>{if(!a)return;c.querySelectorAll('.on').forEach(x=>x.classList.remove('on'));a.classList.add('on');o.textContent=a.getAttribute('aria-label')};
c.addEventListener('mouseover',v=>on(v.target.closest('a')));c.addEventListener('focusin',v=>on(v.target.closest('a')));
/* 손가락으로는 막대가 좁으므로 첫 번째 누름은 숫자만 보여 주고, 같은 막대를 다시 누르면 그달 페이지로 간다 */
let t=null,touch=false;c.addEventListener('pointerdown',v=>{touch=v.pointerType!=='mouse'});
c.addEventListener('click',v=>{const a=v.target.closest('a');if(a&&touch&&t!==a){v.preventDefault();t=a;on(a)}})})()
</script>'''
def few(n): return f'{n}개'+(' · 표본 적음' if n<FEW else '')
def bars(rows,unit='개',top=None):
    """rows: (이름 html, 작은 글씨, 값, 값의 글자)"""
    m=top or max(r[2] for r in rows)
    return '<ul class="rw">'+''.join(f'<li><span class="nm">{a}{f"<small>{e(s)}</small>" if s else ""}</span><span class="br"><i style="width:{v/m*100:.1f}%"></i></span><span class="vl">{e(t or f"{v:,}{unit}")}</span></li>' for a,s,v,t in rows)+'</ul>'
def ranges(rows,fmt,rng):
    """rows: (이름, 작은 글씨, [아래, 중간, 위]). 막대는 가운데 절반, 세로선은 중간값"""
    m=max(q[2] for _,_,q in rows)*1.04
    return '<ul class="rw wd">'+''.join(f'<li><span class="nm">{a}<small>{e(s)}</small></span><span class="rg"><i style="left:{q[0]/m*100:.1f}%;width:{max(.6,(q[2]-q[0])/m*100):.1f}%"></i><u style="left:{q[1]/m*100:.1f}%"></u></span><span class="vl">{e(fmt(q[1]))}<small>{e(rng(q[0],q[2]))}</small></span></li>' for a,s,q in rows)+'</ul>'
KEY='<div class="kv"><span><i class="d"></i>중간값</span><span><i class="c1" style="opacity:.6"></i>가운데 절반이 들어가는 범위 (눈금은 0부터)</span></div>'
def page(D,W,BW,BM,BC,MS,vol,jo,out,TODAY,CHECKED,clink,klink):
    """(설명, 본문 html)을 돌려준다. vol: 상품의 국내 예측가(원), out: 이미 나온 상품인지, clink·klink: 캐릭터·제조사 페이지로 잇는 링크"""
    now=TODAY.year*12+TODAY.month; S=[]; T=[]
    man=lambda v: f'약 {v/10000:.1f}만 원'.replace('.0만','만')
    mr=lambda a,b: f'{a/10000:.1f}만~{b/10000:.1f}만'.replace('.0만','만')
    def sec(i,h,say,body,note=''): S.append(f'<section id="{i}" aria-labelledby="h-{i}"><h2 id="h-{i}">{e(h)}</h2><p class="say">{say}</p>{body}{f"<p class=nt>{note}</p>" if note else ""}</section>')
    def tile(i,a,b,c): T.append(f'<a href="#{i}"><span>{e(a)}</span><b>{e(b)}</b><span>{e(c)}</span></a>')
    sl=lambda s: [x for x in D if x['t']=='scale' and x['sl']==s+' 스케일']
    G=[(s+' 스케일',sl(s)) for s in ('1/3','1/4','1/5','1/6','1/7','1/8','1/12')]+[('figma',[x for x in D if x['t']=='figma']),('넨도로이드',[x for x in D if x['t']=='nendo'])]
    # 가격대
    rows=[(e(n),few(len(p)),quart(p)) for n,v in G if len(p:=[vol(x) for x in v if x.get('y')])>=MIN]
    skip=[n for n,v in G if 0<sum(1 for x in v if x.get('y'))<MIN]
    if rows:
        d={a:q for a,_,q in rows}; q7=d.get('1/7 스케일')
        if q7: tile('price','1/7 스케일 중간 가격',man(q7[1]),'국내 판매 예측가')
        gp=sum(1 for x in sl('1/8') if '(Gift+)' in x['n'])
        sec('price','크기와 종류별 가격대',f'1/7 스케일은 절반이 {e(mr(q7[0],q7[2]))} 원 사이에 있습니다.' if q7 else '종류마다 가격대가 다릅니다.',ranges(rows,man,mr)+KEY,
            '중간값은 가격 순으로 줄 세웠을 때 한가운데 있는 값입니다.'+(f' 1/8 스케일에는 가격이 낮은 Gift+ 시리즈 {gp}개가 들어 있어 중간값이 내려갑니다.' if gp>=5 else '')+(f' {e(", ".join(skip))}은 가격을 아는 상품이 {MIN}개보다 적어 뺐습니다.' if skip else ''))
    # 제조사별: 비율이 같은 것끼리만
    M=collections.defaultdict(list)
    for x in sl('1/7'):
        if x.get('y'): M[x['mk']].append(vol(x))
    rows=sorted(((n,few(len(p)),quart(p)) for n,p in M.items() if len(p)>=MIN),key=lambda r:(r[2][1],r[0]))
    if len(rows)>=3:
        sec('maker','제조사별 1/7 스케일 가격대',f'중간값은 {jo(e(rows[0][0]),"이","가")} {e(man(rows[0][2][1]))}으로 가장 낮고, {jo(e(rows[-1][0]),"이","가")} {e(man(rows[-1][2][1]))}으로 가장 높습니다.',ranges([(klink(a),b,q) for a,b,q in rows],man,mr)+KEY,
            f'크기가 다르면 가격을 비교할 수 없어 1/7 스케일만 모았습니다. 같은 1/7이라도 받침대나 장식이 크면 비싸지므로, 어느 제조사가 비싸게 판다는 뜻은 아닙니다. 상품이 {MIN}개보다 적은 제조사는 뺐습니다.')
    # 첫 발매 연도별 가격
    Y=collections.defaultdict(list)
    for x in sl('1/7'):
        if x.get('y') and x['r'] and x['r'][0][1]=='최초': Y[x['r'][0][0][:4]].append(vol(x))
    rows=[(f'{y}년'+(' (예정 포함)' if int(y)>=TODAY.year else ''),few(len(p)),quart(p)) for y,p in sorted(Y.items()) if len(p)>=FEW]
    if len(rows)>=3:
        a,b=rows[0][2][1],rows[-1][2][1]; c=round((b-a)/a*100)
        sec('year','1/7 스케일, 첫 발매 연도별 가격대',f'{rows[0][0]}에 나온 상품의 중간값은 {man(a)}, {rows[-1][0].split()[0]} 상품은 {man(b)}입니다'+(f' ({abs(c)}% {"높음" if c>0 else "낮음"}).' if c else '.'),ranges(rows,man,mr)+KEY,
            '모든 해를 지금의 환산 비율로 계산했으므로 환율 변화는 들어 있지 않습니다. 해마다 실린 상품의 종류가 달라서 물가가 그만큼 올랐다는 뜻은 아닙니다.')
    # 크기
    rows=[(e(n),few(len(p)),quart(p)) for n,v in G if len(p:=[h for x in v if (h:=height(x))])>=MIN]
    if rows:
        d={a:q for a,_,q in rows}; q=d.get('1/7 스케일'); cm=lambda v: f'{v:.1f}cm'.replace('.0cm','cm')
        sec('size','실제 높이는 몇 cm일까',f'1/7 스케일은 절반이 {cm(q[0])}에서 {cm(q[2])} 사이입니다. 진열장 칸 높이를 정할 때 참고하세요.' if q else '종류별 실제 높이입니다.',ranges(rows,cm,lambda a,b:f'{a:.0f}~{b:.0f}cm' if round(a)!=round(b) else f'대부분 {a:.0f}cm')+KEY,'제조사가 적은 높이입니다. 받침대를 넣어 재는지는 상품마다 다르고, 앉거나 누운 자세는 더 낮습니다.')
    # 예약 마감 → 발매
    TN=(('scale','스케일'),('nendo','넨도로이드'))
    def hist(v,cut):
        """cut: (이름, 부터, 까지). 비율(%)로 그린다"""
        c=[(n,sum(1 for a in v if lo<=a<=hi)) for n,lo,hi in cut]; return bars([(e(n),f'{k}개',k/len(v)*100,f'{round(k/len(v)*100)}%') for n,k in c],top=max(1,max(k for _,k in c))/len(v)*100)
    def pair(V,cut): return '<div class="two">'+''.join(f'<div><h3>{n} {len(V[t])}개</h3>{hist(V[t],cut)}</div>' for t,n in TN if len(V[t])>=MIN)+'</div>'
    V={t:[g for x in D if x['t']==t and x.get('dl') and len(x['r'])==1 and (g:=ix(x['r'][0][0])-ix(x['dl']))>=0] for t,_ in TN}
    md=lambda V: {t:statistics.median(v) for t,v in V.items() if len(v)>=MIN}
    m=md(V)
    if 'scale' in m:
        tile('wait','스케일, 예약 마감 뒤 발매까지',span(m['scale']),'중간값, 제조사 발매 기준')
        sec('wait','예약이 끝나고 얼마나 기다릴까','중간값은 '+', '.join(f'{n} {span(m[t])}' for t,n in TN if t in m)+'입니다.',pair(V,(('3개월 이내',0,3),('4~6개월',4,6),('7~9개월',7,9),('10~12개월',10,12),('1년 넘게',13,999))),
            '제조사의 예약 마감일이 있고 재판된 적 없는 상품만 셌습니다. 아직 나오지 않은 상품은 지금 공개된 발매 예정월로 계산했으므로, 발매가 미뤄지면 더 길어집니다.')
    # 국내 입고
    v=[ix(x['am'][0])-ix(x['r'][-1][0]) for x in D if x.get('am') and x['r']]
    if len(v)>=FEW:
        c=[('발매한 달',sum(1 for a in v if a<=0)),('발매 다음 달',sum(1 for a in v if a==1)),('발매 두 달 뒤',sum(1 for a in v if a==2)),('석 달 뒤부터',sum(1 for a in v if a>2))]; b=max(c,key=lambda r:r[1]); p=round(b[1]/len(v)*100)
        tile('korea','국내 입고 시기',b[0],f'{len(v)}개 가운데 {p}%')
        sec('korea','일본 발매 뒤 국내에는 언제 들어올까',f'국내 판매처에 입고월이 적힌 {len(v)}개 가운데 {p}%가 {b[0]}입니다.',bars([(n,'',k,f'{k}개 ({round(k/len(v)*100)}%)') for n,k in c]),
            '판매처 상품명에 적힌 입고월을 제조사 발매월과 비교했습니다. 예정으로 적힌 것도 있어 실제 도착일과 다를 수 있습니다. 제조사 발매월보다 이른 입고월은 미뤄지기 전 표기로 보고 뺐습니다.')
    # 재고
    B=[('1~3개월',1,3),('4~6개월',4,6),('7~12개월',7,12),('1년 넘게',13,9999)]; r=[]
    for n,lo,hi in B:
        v=[x for x in D if x.get('pr') and x['r'] and lo<=now-ix(x['r'][-1][0])<=hi]; k=sum(1 for x in v if any(p[1]==0 for p in x['pr'].values()))
        if len(v)>=MIN: r.append((n,f'{len(v)}개 중 {k}개'+(' · 표본 적음' if len(v)<FEW else ''),k/len(v)*100,f'{round(k/len(v)*100)}%'))
    if len(r)>=3:
        ps=sorted({n for x in D for n in x.get('pr',{})})
        sec('stock','발매 뒤 국내 재고는 얼마나 남아 있을까',f'한 곳 이상에서 살 수 있는 상품이 발매 {r[0][0]} 뒤에는 {r[0][3]}, {r[-1][0]} 지나면 {r[-1][3]}입니다.',bars(r,top=100),
            f'가격을 자동으로 확인하는 국내 판매처 {len(ps)}곳({e(", ".join(ps))})에 등록된 상품만 셌습니다. 다른 판매처에는 재고가 있을 수 있습니다. 같은 상품을 계속 지켜본 기록이 아니라 지금 시점의 상태이며, 재판된 상품은 최근 재판부터 셉니다.')
    # 재판
    V={t:[ix(x['r'][1][0])-ix(x['r'][0][0]) for x in D if x['t']==t and x.get('rn') and len(x['r'])==x['rn']+1 and x['r'][0][1]=='최초'] for t,_ in TN}; m=md(V)
    if m:
        t,n=next(a for a in TN if a[0] in m); tile('re',f'{n}, 첫 재판까지',span(m[t]),'재판된 상품의 중간값')
        sec('re','첫 재판까지 걸린 기간','중간값은 '+', '.join(f'{n} {span(m[t])}' for t,n in TN if t in m)+'입니다.',pair(V,(('1년 이내',0,12),('1~2년',13,24),('2~3년',25,36),('3~4년',37,48),('4년 넘게',49,999))),
            '재판됐거나 재판이 예정된 상품 가운데 발매월이 모두 확인된 것만 셌습니다. 재판되지 않은 상품은 들어 있지 않으므로, 기다리면 재판된다는 뜻이 아닙니다.')
    # 월별
    R=[mk(i) for i in range(now-12,now+12)]; K=(('scale','스케일','c1'),('nendo','넨도로이드','c2'),('figma','figma','c3'))
    C={m:{t:sum(1 for x in BM.get(m,[]) if x['t']==t) for t,_,_ in K} for m in R}; tot={m:sum(c.values()) for m,c in C.items()}; top=max(tot.values())
    f=lambda m: f'{m[:4]}년 {int(m[5:])}월'
    if top:
        H=196; lab=lambda m: f'{f(m)} {tot[m]}개'+(': '+', '.join(f'{n} {C[m][t]}개' for t,n,_ in K if C[m][t]) if tot[m] else '')
        cols=''.join((f'<a href="../m/{m}.html"' if m in MS else '<a')+f' aria-label="{lab(m)}"{" class=now" if m==mk(now) else ""}>'+''.join(f'<i class="{c}" style="height:{max(2,C[m][t]/top*H-2):.0f}px"></i>' for t,_,c in reversed(K) if C[m][t])+'</a>' for m in R)
        ax=''.join(f'<span>{(m[2:4]+"년 " if i==0 or m[5:]=="01" else "")+str(int(m[5:]))+"월" if i%6==0 else ""}</span>' for i,m in enumerate(R))
        b=max(R,key=lambda m:tot[m]); nx=[m for m in R if ix(m)>=now]; 
        tb='<details><summary>표로 보기</summary><table><thead><tr><th>달</th>'+''.join(f'<th>{n}</th>' for _,n,_ in K)+'<th>합계</th></tr></thead><tbody>'+''.join(f'<tr><td>{f"<a href=../m/{m}.html>{f(m)}</a>" if m in MS else f(m)}</td>'+''.join(f'<td>{C[m][t]}</td>' for t,_,_ in K)+f'<td>{tot[m]}</td></tr>' for m in R)+'</tbody></table></details>'
        sec('month','월별 발매 수',f'최근 1년과 앞으로 1년 가운데 가장 많은 달은 {f(b)}로, {tot[b]}개입니다.','<div class="kv">'+''.join(f'<span><i class="{c}"></i>{n}</span>' for _,n,c in K)+f'</div><p class="rd" id="rd" aria-live="polite">{lab(mk(now))}</p><div class="co">{cols}</div><div class="cx" aria-hidden="true">{ax}</div>'+tb,
            '테두리를 친 막대가 이번 달입니다. 재판도 넣어 셌습니다. 지난 달들은 사이트에 실리지 않은 상품이 많아 실제보다 적고, 먼 달은 아직 공개되지 않은 상품이 많아 앞으로 늘어납니다. 발매가 늘었는지 줄었는지 비교하는 데에는 맞지 않습니다.')
    # 원작, 캐릭터
    w=sorted(BW,key=lambda k:(-len(BW[k]),W[k]['n']))[:15]
    def mix(v): return ', '.join(f'{n} {c}' for t,n,_ in K if (c:=sum(1 for x in v if x['t']==t)))
    if w: sec('work','많이 실린 원작',f'{jo(e(W[w[0]]["n"]),"이","가")} {len(BW[w[0]])}개로 가장 많습니다. 원작 {len(BW)}개 가운데 위에서부터 {len(w)}개입니다.',bars([(f'<a href="../w/{e(k)}.html">{e(W[k]["n"])}</a>',mix(BW[k]),len(BW[k]),'') for k in w]),'사이트에 실린 상품 수이며 판매량이나 인기 순위가 아닙니다.')
    c=sorted(BC,key=lambda k:(-len(BC[k]),k[1]))[:15]   # 같은 캐릭터의 다른 표기는 build.py가 data/chars.json으로 이미 묶었다
    if c: sec('chara','많이 실린 캐릭터',f'{jo(e(c[0][1]),"이","가")} {len(BC[c[0]])}개로 가장 많습니다.',bars([(clink(k),mix(BC[k]),len(BC[k]),'') for k in c]),'여러 캐릭터가 함께 있는 상품은 캐릭터마다 한 번씩 세고, 레이싱 미쿠 같은 버전은 하츠네 미쿠에도 들어 있습니다. 판매량이나 인기 순위가 아닙니다.')
    # 외형
    A=[x for x in D if x['t']=='scale' and x.get('a')]
    def look(k,name=lambda v:v):
        c=collections.Counter(v for x in A for v in (lambda a:a if isinstance(a,list) else [a] if a else [])(x['a'].get(k))); return bars([(e(name(v)),'',n,'') for v,n in sorted(c.items(),key=lambda r:(-r[1],r[0]))[:8]]) if c else '',sorted(c.items(),key=lambda r:(-r[1],r[0]))
    hb,hc=look('h'); ob,oc=look('o')
    if hc and oc: sec('look','스케일 피규어의 머리색과 의상',f'머리색은 {jo(e(hc[0][0]),"이","가")}, 의상은 {jo(e(oc[0][0]),"이","가")} 가장 많습니다.',f'<div class="two"><div><h3>머리색</h3>{hb}</div><div><h3>의상</h3>{ob}</div></div>',f'대표 사진을 보고 분류한 기록입니다. 스케일 피규어 {sum(1 for x in D if x["t"]=="scale")}개 가운데 외형이 기록된 {len(A)}개만 셌고, 머리색이 둘 이상이면 각각 셌습니다.')
    n=len(D); day=f'{TODAY.year}년 {TODAY.month}월 {TODAY.day}일'; cy,cm_,cd=CHECKED.split('-')
    ds=f'피규어 {n}개의 가격대, 실제 높이, 예약 뒤 기다리는 기간, 국내 입고 시기, 재판 간격을 자동으로 정리했습니다.'
    top=f'<div class="w st">{CSS}<p>이 사이트에 실린 피규어 {n:,}개를 자동으로 세어 정리했습니다. {day} 기준이며, 새 상품이 모이면 숫자도 바뀝니다.</p><p class="nt" style="margin-top:6px">시장 전체를 조사한 통계가 아닙니다. 공식 사진을 쓸 수 없는 일부 제조사의 상품은 사이트에 없고, 오래된 상품은 적게 실려 있습니다. 가격은 제조사 정가(엔)에 국내 판매 비율을 곱한 예측가이며, 그 비율은 {cy}년 {int(cm_)}월 {int(cd)}일까지 확인한 판매가로 구했습니다. <a href="../about.html">계산 방법</a></p><div class="tl">{"".join(T)}</div>'
    return ds,top+''.join(S)+'</div>'+JS
