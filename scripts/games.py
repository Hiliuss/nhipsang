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
jobs=[
 [
  "GameK",
  "Online",
  "https://gamek.vn/mmo.rss"
 ],
 [
  "GameK",
  "PC & console",
  "https://gamek.vn/pc-console.rss"
 ],
 [
  "GameK",
  "eSports",
  "https://gamek.vn/esport.rss"
 ],
 [
  "GameK",
  "Mobile",
  "https://gamek.vn/mobile-social.rss"
 ],
 [
  "GameK",
  "Phần cứng",
  "https://gamek.vn/gaming-gear.rss"
 ],
 [
  "GameK",
  "Ngành game",
  "https://gamek.vn/thi-truong.rss"
 ],
 [
  "XemGame",
  "eSports",
  "https://www.xemgame.com/esports/feed"
 ],
 [
  "XemGame",
  "Online",
  "https://www.xemgame.com/tin-game/game-online/feed"
 ],
 [
  "XemGame",
  "Mobile",
  "https://www.xemgame.com/tin-game/game-mobile/feed"
 ],
 [
  "XemGame",
  "Cộng đồng",
  "https://www.xemgame.com/feed"
 ],
 [
  "PlayStation",
  "PlayStation",
  "https://blog.playstation.com/feed/"
 ],
 [
  "Xbox Wire",
  "Xbox",
  "https://news.xbox.com/en-us/feed/"
 ],
 [
  "Gematsu",
  "PC & console",
  "https://www.gematsu.com/feed"
 ],
 [
  "Nintendo Life",
  "Nintendo",
  "https://www.nintendolife.com/feeds/latest"
 ],
 [
  "Rock Paper Shotgun",
  "PC",
  "https://www.rockpapershotgun.com/feed"
 ],
 [
  "GamesIndustry.biz",
  "Ngành game",
  "https://www.gamesindustry.biz/feed"
 ],
 [
  "Game Developer",
  "Ngành game",
  "https://www.gamedeveloper.com/rss.xml"
 ],
 [
  "Esports Insider",
  "eSports",
  "https://esportsinsider.com/feed"
 ],
 [
  "Massively OP",
  "Online",
  "https://massivelyop.com/feed/"
 ],
 [
  "Pocket Gamer",
  "Mobile",
  "https://www.pocketgamer.com/rss/"
 ],
 [
  "Indie Games Plus",
  "Indie",
  "https://www.indiegamesplus.com/feed"
 ],
 [
  "PC Gamer",
  "PC",
  "https://www.pcgamer.com/feeds.xml"
 ]
]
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
   if re.search(r'\b(betting|bet365|gambling|odds|casino|nhà cái|cá cược)\b',title,re.I) or not title or not href:continue
   date=clean(el.findtext('pubDate'))
   try:
    at=dt.datetime.strptime(date,'%m/%d/%Y %I:%M:%S %p') if re.match(r'\d+/',date) else parsedate_to_datetime(date)
    at=(at if at.tzinfo else at.replace(tzinfo=dt.timezone(dt.timedelta(hours=7)))).astimezone(utc)
   except (ValueError,TypeError,OverflowError):continue
   if not dt.timedelta(0)<=now-at<dt.timedelta(days=14):continue
   desc=el.findtext('description') or ''
   pics=re.findall(r'<img[^>]*?\bsrc=["\']([^"\']+)',desc+" "+(el.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or ""),re.I)
   pics+=[a.get('url','') for a in el if a.tag.split('}')[-1] in ('enclosure','thumbnail','content') and not a.get('type','').startswith(('video','audio'))]
   pics=[i for i in pics if not re.search(r"emoji|avatar|gravatar|\.svg|pixel\.",i,re.I)]
   image=next((secure(urljoin(href,html.unescape(i))) for i in pics if i and not i.endswith(('.mp3','.mp4'))),'')
   summary=clean(re.split(r'The post |The article |Read more|Bài viết ',desc)[0])
   summary=re.sub(r'^\(Dân trí\)\s*[-–]\s*','',summary)
   if len(summary)>230:summary=summary[:225].rsplit(' ',1)[0]+'…'
   if summary==title:summary=''
   tags=[topic]
   txt=title+' '+summary+' '+' '.join(k.text or '' for k in el.findall('category'))
   for tag,rule in [('Chơi đơn','single[ -]?player|chơi đơn|offline|solo campaign|one.player|story[- ]driven'),('Online','multiplayer|mmorpg|online|co-op|moba|battle royale'),('Đánh giá','review|đánh giá'),('Ra mắt','ra mắt|phát hành|launch|release date|out now'),('eSports','esport|giải đấu|tuyển thủ|lck|lpl|vcs'),('Indie','indie'),('Mobile','android|ios|mobile'),('PC','steam|pc'),('PlayStation','ps5|ps4|playstation'),('Xbox','xbox'),('Nintendo','switch|nintendo')]:
    if tag not in tags and re.search(r'\b('+rule+r')\b',txt,re.I):tags.append(tag)
   if name=='GameK':
    if re.search('hot girl|anime|cosplay|hiếp dâm|nghị viên|nhan sắc|fanfic|dragon ball|khoe sắc|streamer|coser|avengers',title,re.I):continue
    if not re.search(r'game|gaming|steam|esports?|lmht|đtcl|pubg|xbox|playstation|nintendo|tuyển thủ|giải đấu|lck|lpl|faker|gumayusi|blg|hle|cktg|aic|liên quân|valorant|tốc chiến|phòng net|gamer|gacha',title,re.I):continue
    if re.search('esport|lmht|đtcl|tuyển thủ|lck|lpl|faker|gumayusi|blg|hle|cktg|aic',title,re.I):topic='eSports';tags=['eSports']+[k for k in tags if k not in ('Online','eSports','Mobile')]
   if topic=='PC & console' or topic in ('Xbox','PlayStation','Nintendo'):tags.append('Console')
   out.append(dict(tags=tags,vi=name in ('GameK','XemGame'),title=title,url=href,source=name,topic=topic,image=image,summary=summary,at=at.isoformat(timespec='seconds')))
  return out
 except Exception as e:
  print(name,topic,str(e)[:85],file=sys.stderr)
  return []
def main():
 target=Path(sys.argv[1] if len(sys.argv)>1 else 'games.json')
 with cf.ThreadPoolExecutor(8) as pool:parts=list(pool.map(fetch,jobs))
 fresh=[a for rows in parts for a in rows[:12]]
 if len(fresh)<20 or len({x['topic'] for x in fresh})<5:raise SystemExit('Insufficient fresh feeds')
 previous=json.loads(target.read_text(encoding='utf8'))['articles'] if target.exists() else []
 merged={}
 for x in fresh+previous:
  if (now-dt.datetime.fromisoformat(x['at'])).total_seconds()>1209600:continue
  key=x['url'].split('?')[0]
  if key not in merged:merged[key]=x
 result=[];counts={};seen=set()
 for x in sorted(merged.values(),key=lambda a:a['at'],reverse=True):
  cat=x['topic']
  name=x['source']
  title=re.sub(r'\W+',' ',x['title'].casefold()).strip()
  if title in seen or counts.get((cat,name),0)>=12 or counts.get(cat,0)>=36:continue
  if any(SequenceMatcher(None,title,t).ratio()>.9 for t in seen if t[:10]==title[:10]):continue
  result.append(x);seen.add(title)
  for k in [cat,(cat,name)]:counts[k]=counts.get(k,0)+1
 print(len(result),sum(bool(a['image']) for a in result),'photos',sum(bool(p) for p in parts),'feeds', {k:v for k,v in counts.items() if type(k)==str})
 target.write_text(json.dumps({'at':now.isoformat(timespec='seconds'),'articles':result},ensure_ascii=False,separators=(',',':')),encoding='utf8')
if __name__=='__main__':main()
