"""Match publisher photos to paragraphs before translation. Never fetch candidate URLs."""
import re
from urllib.parse import urljoin,urlsplit,unquote
from html.parser import HTMLParser

class Stream(HTMLParser):
 blocks=('p','h2','h3','h4','li','blockquote')
 def __init__(self):
  super().__init__()
  self.stack=[];self.items=[];self.buf=None
 def handle_starttag(self,tag,attrs):
  a={k:v or '' for k,v in attrs}
  if tag=='img':
   if not any(t[1] for t in self.stack):self.items.append(a)
   return
  if tag in ('br','link','meta','input','hr','source','area','base','col','embed','param','track','wbr'):return
  block=tag in ('aside','nav','footer','noscript','button','header','script','style') or re.search(r'(^|[-_ ])(related|recommend|advert|author|social|share|promo|avatar|banner|sponsor|icon|widget|sidebar|ads)([-_ ]|$)',a.get('class',''),re.I)
  self.stack.append((tag,bool(block)))
  if tag in self.blocks:self.buf=[]
 def handle_data(self,s):
  if self.buf is not None:self.buf.append(s)
 def handle_endtag(self,tag):
  if tag in self.blocks and self.buf is not None:
   self.items.append(''.join(self.buf));self.buf=None
  for i in range(len(self.stack)-1,-1,-1):
   if self.stack[i][0]==tag:
    del self.stack[i:]
    break

CDN='vnecdn.net tuoitre.vn mediacdn.vn thanhnien.vn dantri.com.vn gamek.vn xemgame.com bbci.co.uk bbc.com googleusercontent.com blogspot.com thehackernews.com playstation.com playstation.net xbox.com xboxlive.com gematsu.com nintendolife.com reedpopcdn.com gamedeveloper.com esportsinsider.com massivelyop.com pocketgamer.com indiegamesplus.com futurecdn.net'.split()
def identity(url):
 path=unquote(urlsplit(url).path).lower()
 if 'nintendolife.com/' in url:return path.rsplit('/',1)[0]
 return re.sub(r'(-\d+x\d+|-\d{3,4}w)?\.(webp|png|jpe?g|avif)$','',path.split('/')[-1])

def illustrations(page,story,parts):
 def key(s):return re.sub(r'[\W_]+','',s.casefold())[:70]
 def select():
  doc=Stream();doc.feed(page.decode('utf-8','replace'));doc.close()
  anchors={key(s):i for i,s in enumerate(parts) if len(key(s))>=4}
  seen={identity(story.get('image') or '')}
  found=[];after=-1;pending=[]
  for e in doc.items:
   if isinstance(e,str):
    i=anchors.get(key(e))
    if i is None or i<=after:continue
    if pending and i-after<=3 and (not found or after-found[-1]['after']>=2):
     found.append(pending[0])
     if len(found)>=5:break
    after=i;pending=[]
    continue
   if after<0 or pending:continue
   if any(e.get(k,'').isdigit() and int(e.get(k))<110 for k in ('width','height')):continue
   for attr in ('data-original','data-src','data-lazy-src','data-original-src','src'):
    raw=(e.get(attr) or '').strip()
    if not raw or len(raw)>1600 or any(c in raw for c in '\n\r\\'):continue
    url=urljoin(story['url'],raw)
    try:
     u=urlsplit(url)
     if u.scheme!='https' or u.username or u.password or u.port not in (443,None) or not u.hostname:continue
     if not any(u.hostname==h or u.hostname.endswith('.'+h) for h in CDN):continue
    except ValueError:continue
    if not re.search(r'\.(jpe?g|webp|png|avif)$',u.path,re.I) or re.search('logo|pixel|spacer|sprite|tracking|placeholder|emoji|avatar|favicon|/ads/',u.path,re.I):continue
    ident=identity(url)
    if ident in seen:break
    seen.add(ident)
    alt=' '.join(e.get('alt','').split())
    if len(alt)>175 or re.search(r'https?:|\.jpg|\.png|^image\s?\d*$',alt,re.I):alt=''
    pending.append(dict(after=after,src=url,alt=alt))
    break
  return found
 try:return select()
 except Exception:return []
