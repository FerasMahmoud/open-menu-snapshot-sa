"""Public menu prices. Never infer branch, serving size or sales channel from a menu's language."""
import datetime,decimal,json,re,html,time,urllib.request as http,urllib.parse as url
from pathlib import Path
from collections import Counter
day=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(hours=3)).date()
def text(s):return ' '.join(html.unescape(re.sub('<[^>]+>',' ',s)).split())
def parse(kind,s):
 if kind=='chefz':
  for val,n in re.findall(r'<div class="menu_item">\s*<em>([0-9.]+) SAR</em>\s*<h4>(.*?)</h4>',s,re.S):
   yield '',text(n),'',val
 elif kind=='toyou':
  for val,n in re.findall(r'<span class="am-amount [^"]*">SAR ([0-9.]+)</span>\s*<span class="am-title [^"]*">(.*?)</span>',s,re.S):
   yield '',text(n),'',val
 else:
  for raw in re.findall(r'<script[^>]+ld\+json[^>]*>(.*?)</script>',s,re.S):
   data=json.loads(raw)
   if not isinstance(data,dict):continue
   for menu in data.get('@graph',[data]):
    if menu.get('@type')!='Menu':continue
    for group in menu.get('hasMenuSection',[]):
     for i in group.get('hasMenuItem',[]):
      offers=i.get('offers') or []
      for o in offers if isinstance(offers,list) else [offers]:
       if o.get('priceCurrency')=='SAR' and str(o.get('availability','InStock')).endswith('InStock'):
        yield group.get('name',''),i['name'],o.get('name',''),o['price']
def fetch(targets):
 rows={};ambiguous=set();errors=[];blocked=set()
 for kind,code,u in targets:
  host=url.urlsplit(u).hostname
  if host in blocked:continue
  if not u.startswith('https://') or host not in ('thechefz.co','toyou.io','freshcuts.sa','qr.finedinemenu.com','twina.sa'):continue
  try:
   time.sleep(1)
   with http.urlopen(http.Request(u,headers={'User-Agent':'OpenMenuSnapshot/1.0'}),timeout=10) as r:
    if url.urlsplit(r.url).path.rstrip('/')!=url.urlsplit(u).path.rstrip('/'):raise ValueError('redirect')
    s=r.read(6000000).decode()
   entries=list(parse(kind,s))
   if not entries:raise ValueError('no prices')
   for sec,n,var,value in entries:
    h=decimal.Decimal(str(value))*100
    if not n.strip() or not h.is_finite() or h<=0 or h!=int(h):continue
    k=(kind,code,u,sec,' '.join(n.split()),var)
    if k in rows and rows[k]!=int(h):ambiguous.add(k)
    rows[k]=int(h)
  except Exception as e:
   status=getattr(e,'code',type(e).__name__)
   errors.append([code,status])
   if status in (403,429):blocked.add(host)
 for k in ambiguous:rows.pop(k,None)
 print('prices',Counter(k[0] for k in rows),'errors',Counter(str(x[1]) for x in errors),'blocked',sorted(blocked),flush=True)
 return dict(day=str(day),rows=[[*k,h] for k,h in rows.items()],errors=errors)
if __name__=='__main__':
 targets=json.loads(Path('sources.json').read_text())
 pool=[]
 for i in range(12):
  idx=(day.toordinal()+i)%12+1
  try:
   with http.urlopen('https://thechefz.co/restaurants-sitemap%d.xml'%idx,timeout=12) as r:
    feed=r.read(5000000).decode()
   pool=list({id:u for u,id in re.findall(r'<loc>(https://thechefz.co/ar/jeddah/[^<>]+?-(\d+)/)</loc>',feed)}.items())
   if pool:break
   time.sleep(1)
  except Exception:break
 offset=(day.toordinal()*24)%max(1,len(pool))
 for code,u in (pool[offset:]+pool[:offset])[:24]:targets.append(['chefz',code,u])
 result=fetch(targets)
 if not result['rows']:raise SystemExit(1)
 Path('snapshot.json').write_text(json.dumps(result,ensure_ascii=False))
