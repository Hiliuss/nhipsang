"""Index public listings for Nhịp Sáng. Never send user inputs to the feed."""
import datetime as dt
import email.utils
import json
import re
import time
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

sources = {
    'remote-customer-support': 'Chăm sóc khách hàng',
    'remote-sales-and-marketing': 'Tiếp thị',
    'remote-design': 'Thiết kế',
    'remote-management-and-finance': 'Vận hành',
    'all-other-remote': 'Khác',
}
now = dt.datetime.now(dt.timezone.utc)
items = {}
for slug, topic in sources.items():
    url = f'https://weworkremotely.com/categories/{slug}-jobs.rss'
    try:
        req = urllib.request.Request(url, headers={'User-Agent':'NhipSang RSS/1.0 (+https://github.com/Hiliuss/nhipsang)'})
        with urllib.request.urlopen(req, timeout=14) as resp:
            tree = ET.fromstring(resp.read(5500000))
        for row in tree.findall('.//item'):
            data = {x.tag.split('}')[-1].lower(): ' '.join((x.text or '').split()) for x in row}
            title = data.get('title','')
            link = data.get('link','').split('?')[0]
            if not title or not re.fullmatch(r'https://weworkremotely\.com/remote-jobs/[^/ ]+/?', link):
                continue
            if re.search(r'\b(engineer|developer|trader|forex|crypto|python|coding|qa tester|programming|backend|frontend|data scientist|ML trainer|devops|sysadmin|programmer|IT support|software architect|cybersecurity|full.stack|systems administrator)\b',title,re.I):
                continue
            try:
                at = email.utils.parsedate_to_datetime(data['pubdate']).astimezone(dt.timezone.utc)
            except (ValueError,TypeError,KeyError):
                continue
            if not 0 <= (now-at).total_seconds() < 30*86400:
                continue
            expires=data.get('expires_at','')
            try:
                expiry = dt.datetime.fromisoformat(expires.replace('Z','+00:00'))
                if not expiry.tzinfo: expiry=expiry.replace(tzinfo=dt.timezone.utc)
                if expiry < now: continue
            except ValueError: expiry = None
            items.setdefault(link,dict(title=title[:200],url=link,topic=topic,at=at.isoformat(),country=data.get('country','')[:120],until=expiry.isoformat() if expiry else '',
                region=(data.get('region') or data.get('location') or '')[:170],
                kind=(data.get('type') or data.get('job_type') or '')[:50]))
        print(slug, len(items), list(data.keys())[:18])
    except Exception as error:
        print(slug,type(error).__name__,str(error)[:90])
    time.sleep(.6)

# Current postings on the employer's own board. "at" records when we saw
# the posting, not when the employer first advertised it.
def consider(job,board,employer):
    cat=job.get("categories") or {}
    place=" ".join([cat.get("location") or "",*(cat.get("allLocations") or [])])
    name=job.get("text") or ""
    where=job.get("workplaceType")
    if where in ("hybrid","on-site") or not (where=="remote" or re.search(r"\bremote\b|work from home",place+" "+name,re.I)):return
    if job.get("country")!="VN" and not re.search(r"\bViet\s?Nam\b|Ho Chi Minh|Hanoi|Da Nang|Hồ Chí Minh",place+" "+name,re.I):return
    if not re.search(r'Vietnamese|AI |rater|annotat|transcri|evaluat|locali[sz]|linguist|data collection|quality control',name,re.I):return
    if re.search(r"developer|engineer\b|on.?site|in.person|manager|hybrid",name,re.I):return
    url=job.get("hostedUrl") or ""
    if not re.fullmatch(r'https://jobs\.lever\.co/'+board+r'/[a-f0-9-]{36}',url):return
    kind=cat.get("commitment") or "Xem tin gốc"
    items[url]=dict(title=name[:175],topic='AI · Tiếng Việt',url=url,at=now.isoformat(),region='Vietnam',country='',kind=kind,board=employer,verifiedListing=True)

for board,employer in [('rws','RWS TrainAI'),('weloglobal','Welo Global'),('tsmg','TSMG')]:
    try:
        for skip in range(0,3000,100):
            url=f'https://api.lever.co/v0/postings/{board}?mode=json&limit=100&skip={skip}'
            req=urllib.request.Request(url,headers={'User-Agent':'NhipSang/1.0 (+https://github.com/Hiliuss/nhipsang)'})
            with urllib.request.urlopen(req,timeout=10) as resp:batch=json.load(resp)
            for job in batch:consider(job,board,employer)
            if len(batch)<100:break
            time.sleep(.35)
    except Exception as error:
        print(board,type(error).__name__)
    print(board,sum(1 for j in items.values() if j.get("board")==employer))

if not any(not j.get('board') for j in items.values()):
    raise SystemExit('No valid listings. Preserve previous results.')
out = dict(at=now.isoformat(), items=sorted(items.values(),key=lambda t:t['at'],reverse=True))
Path('opportunities.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding='utf8')
