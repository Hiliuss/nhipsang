"""Build a public headline index from publisher RSS. No credentials or personal data."""
import os,sys,json,re,html,concurrent.futures as cf, datetime as dt
from urllib.request import Request,urlopen
from urllib.parse import urlsplit,urljoin
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET
from pathlib import Path
from time import sleep
from difflib import SequenceMatcher
utc=dt.timezone.utc
now=dt.datetime.now(utc)
sources={
 'VnExpress':('vnexpress.net','thoi-su the-gioi kinh-doanh khoa-hoc-cong-nghe phap-luat giao-duc suc-khoe the-thao giai-tri du-lich gia-dinh bat-dong-san oto-xe-may tin-noi-bat'),
 'Dân trí':('dantri.com.vn','thoi-su the-gioi kinh-doanh cong-nghe phap-luat giao-duc suc-khoe the-thao giai-tri du-lich doi-song bat-dong-san o-to-xe-may su-kien khoa-hoc lao-dong-viec-lam thoi-tiet'),
 'Tuổi Trẻ':('tuoitre.vn','thoi-su the-gioi kinh-doanh nhip-song-so phap-luat giao-duc suc-khoe the-thao giai-tri du-lich - - xe - khoa-hoc - - van-hoa'),
 'Thanh Niên':('thanhnien.vn','chinh-tri the-gioi kinh-te cong-nghe'),
}
topics='Việt Nam|Thế giới|Kinh tế|Công nghệ|Pháp luật|Giáo dục|Sức khỏe|Thể thao|Giải trí|Du lịch|Đời sống|Bất động sản|Xe|Tiêu điểm|Khoa học|Việc làm|Thời tiết|Văn hóa'.split('|')
jobs=[(s,t,'https://'+host+'/rss/'+slug+'.rss') for s,(host,ls) in sources.items() for t,slug in zip(topics,ls.split()) if slug!='-']
jobs.extend([('The Hacker News','An ninh mạng','https://feeds.feedburner.com/TheHackersNews'),('BBC News','Thế giới','https://feeds.bbci.co.uk/news/world/rss.xml'),('BBC News','Công nghệ','https://feeds.bbci.co.uk/news/technology/rss.xml'),('BBC News','Khoa học','https://feeds.bbci.co.uk/news/science_and_environment/rss.xml')])
def clean(s):
 return ' '.join(html.unescape(re.sub(r'<[^>]*>',' ',s or '')).split())
def secure(s):
 try:
  u=urlsplit(s)
  return s if u.scheme=='https' and u.hostname and not u.username else ''
 except ValueError:return ''
def fetch(job):
 name,topic,url=job
 try:
  with urlopen(Request(url,headers={'User-Agent':'NhipSang RSS reader/1.0'}),timeout=11) as f:
   raw=f.read(3000000)
  if b'<!ENTITY' in raw:raise ValueError('DTD')
  root=ET.fromstring(raw)
  out=[]
  for el in root.iter('item'):
   title=clean(el.findtext('title'))
   href=secure((el.findtext('link') or '').strip())
   if not title or not href:continue
   date=clean(el.findtext('pubDate'))
   try:
    at=dt.datetime.strptime(date,'%m/%d/%Y %I:%M:%S %p') if re.match(r'\d+/',date) else parsedate_to_datetime(date)
    at=(at if at.tzinfo else at.replace(tzinfo=dt.timezone(dt.timedelta(hours=7)))).astimezone(utc)
   except (ValueError,TypeError,OverflowError):continue
   if not dt.timedelta(0)<=now-at<dt.timedelta(hours=72):continue
   desc=el.findtext('description') or ''
   pics=re.findall(r'<img[^>]*?\bsrc=["\']([^"\']+)',desc,re.I)
   pics+=[a.get('url','') for a in el if a.tag.split('}')[-1] in ('enclosure','thumbnail','content') and not a.get('type','').startswith(('video','audio'))]
   image=next((secure(urljoin(href,html.unescape(i))) for i in pics if i and not i.endswith(('.mp3','.mp4'))),'')
   summary=clean(desc)
   summary=re.sub(r'^\(Dân trí\)\s*[-–]\s*','',summary)
   if len(summary)>230:summary=summary[:225].rsplit(' ',1)[0]+'…'
   if summary==title:summary=''
   out.append(dict(title=title,url=href,source=name,topic=topic,image=image,summary=summary,at=at.isoformat(timespec='seconds')))
  return out
 except Exception as e:
  print(name,topic,str(e)[:85],file=sys.stderr)
  return []
def main():
 target=Path(sys.argv[1] if len(sys.argv)>1 else 'news.json')
 with cf.ThreadPoolExecutor(8) as pool:parts=list(pool.map(fetch,jobs))
 fresh=[a for rows in parts for a in rows[:12]]
 if len(fresh)<20 or len({x['topic'] for x in fresh})<5:raise SystemExit('Insufficient fresh feeds')
 previous=json.loads(target.read_text(encoding='utf8'))['articles'] if target.exists() else []
 leads={x['url'] for x in fresh if x['topic']=='Tiêu điểm'}
 merged={}
 for x in fresh+previous:
  if (now-dt.datetime.fromisoformat(x['at'])).total_seconds()>259200:continue
  key=x['url'].split('?')[0]
  if key not in merged:merged[key]=x
  if x['url'] in leads:merged[key]['featured']=True
 result=[];counts={};seen=set()
 for x in sorted(merged.values(),key=lambda a:a['at'],reverse=True):
  cat=x['topic']
  name=x['source']
  title=re.sub(r'\W+',' ',x['title'].casefold()).strip()
  if title in seen or counts.get((cat,name),0)>=7 or counts.get(cat,0)>=19:continue
  if any(SequenceMatcher(None,title,t).ratio()>.9 for t in seen if t[:10]==title[:10]):continue
  result.append(x);seen.add(title)
  for k in [cat,(cat,name)]:counts[k]=counts.get(k,0)+1
 print(len(result),sum(bool(a['image']) for a in result),'photos',sum(bool(p) for p in parts),'feeds', {k:v for k,v in counts.items() if type(k)==str})
 target.write_text(json.dumps({'at':now.isoformat(timespec='seconds'),'articles':result},ensure_ascii=False,separators=(',',':')),encoding='utf8')
if __name__=='__main__':main()
