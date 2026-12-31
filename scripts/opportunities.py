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
if not items:
    raise SystemExit('No valid listings. Preserve previous results.')
out = dict(at=now.isoformat(), items=sorted(items.values(),key=lambda t:t['at'],reverse=True))
Path('opportunities.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding='utf8')
