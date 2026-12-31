"""Editorial safeguards for the news desk. Originals stay inside the owner-only reader."""
import json,re,unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET

EDITS=json.loads(Path(__file__).with_name('news_edits.json').read_text(encoding='utf8'))
ENGINE='nllb-news-v3'
nlp=None
def start():
 global nlp
 try:
  import en_core_web_sm
  nlp=en_core_web_sm.load(disable=['tagger','parser','attribute_ruler','lemmatizer'])
 except ImportError as error:
  print('Using built-in name rules',repr(error))
 else:print('News NER ready')

# Exact phrases take precedence over the statistical recognizer.
terms="""Al Jazeera|Al-Tayeb Hassan|Andrew Mountbatten Windsor|New Mexico|Epstein|Gedaref|Rose Parade|Tournament of Roses|The New York Times|The Washington Post|The Guardian|Wall Street Journal|The Hacker News|Google DeepMind|Google Cloud|Google Play|Gemini 4|OpenAI|Anthropic|ChatGPT|Microsoft|Windows|Apple|Amazon|Android|Facebook|YouTube|Meta AI|Meta|Google|TikTok|iPhone|WhatsApp|Instagram|Chrome|Disney|Netflix|Tesla|GitHub|Cloudflare|Nvidia|NVIDIA|Citrix NetScaler|Trellix HX Console|Trellix HX|VMware vCenter|PaperCut NG|PaperCut|SOCRadar|Zoho|HaloPSA|Halo2Shell|Alexandr Wang|Seyi Vibez|Elon Musk|Donald Trump|Taylor Swift|Bill Gates|Tim Cook|Zelensky|Liverpool|Manchester United|Manchester City|Real Madrid|Arsenal|Chelsea|Sussex|Kashmir|California|New York|New Jersey|Los Angeles|San Francisco|Washington|London|Northern Ireland|United Kingdom""".split('|')
known=re.compile(r'(?<!\w)(?:'+'|'.join(re.escape(x) for x in sorted(terms,key=len,reverse=True))+r')(?!\w)')
special=re.compile(r'(?<!\w)(?:CVE-\d{4}-\d{4,}|[A-Za-z]\w*(?:[a-z][A-Z]|\d[A-Za-z])\w*|[A-Z]{2,}[A-Z0-9-]*|[A-Za-z]+-\d+)(?!\w)')
common={'US','UK','EU','UN','U.S.','U.K.','the US','the UK','the EU','the UN','United States','the United States','New Year','New Year’s Day','New Year’s','Christmas','East Coast','West Coast','Summer','Winter','English','Chinese','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday','January','February','March','April','May','June','July','August','September','October','November','December'}
def entities(s,doc=None):
 ranges=[]
 def mark(a,b):
  text=s[a:b].strip()
  if text.startswith(('the ','The ')) and not known.fullmatch(text):
   a+=4;text=s[a:b]
  if text.endswith(("'s","’s")):b-=2;text=s[a:b]
  if len(text)<2 or text in common or not any(x.isupper() for x in text):return
  if any(l<b and a<r for l,r in ranges):return
  ranges.append((a,b))
 if doc is not None:
  for e in doc.ents:
   if e.label_ in ('PERSON','PRODUCT','ORG','WORK_OF_ART','EVENT','FAC') and len(e.text.split())<=5 and not re.search(r'\b(?:of|to|and|on|for|from|in|after|before|with|at|the)\b',e.text.lstrip(' ').removeprefix('the ')) and not any(z in e.text for z in ('\n',',',':')):
    mark(e.start_char,e.end_char)
 for m in known.finditer(s):mark(*m.span())
 for m in special.finditer(s):mark(*m.span())
 return sorted(ranges)

def normalize(s):
 return re.sub(r'\s+([,.;:!?])',r'\1',' '.join(s.replace('▁',' ').replace('⁇',' ').split()))
def translate(lines,model):
 # Keep the whole sentence for context. If the model loses a protected slot,
 # translate only the surrounding words and concatenate the original names.
 chunks=[]
 for i,line in enumerate(lines):
  for phrase in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9“"])',line):
   if phrase.strip():chunks.append((i,phrase))
 docs=nlp.pipe((s for _,s in chunks),batch_size=32) if nlp else [None]*len(chunks)
 masked=[];plans=[]
 for (_,s),doc in zip(chunks,docs):
  cursor=0;items=[];strings=[];msg=''
  for a,b in entities(s,doc):
   key=str(873201+len(items))
   while key in s or any(key==k for k,_ in items):key=str(int(key)+1)
   items.append((key,s[a:b]))
   gap=s[cursor:a]
   strings.append(gap);msg+=gap+key;cursor=b
  strings.append(s[cursor:])
  masked.append(msg+s[cursor:]);plans.append((items,strings))
 outputs=model(masked)
 missing=[];pieces=[]
 for i,(names,gaps) in enumerate(plans):
  translated=outputs[i]
  if names and not all(translated.count(k)==1 for k,_ in names):
   missing.append(i)
   pieces.extend(x for x in gaps if re.search('[A-Za-z]',x))
   continue
  for k,v in names:translated=translated.replace(k,v)
  outputs[i]=translated
 fragments=iter(model(pieces)) if pieces else iter(())
 for i in missing:
  names,gaps=plans[i];rebuilt=[]
  for j,g in enumerate(gaps):
   if g.strip():rebuilt.append((next(fragments) or g) if re.search('[A-Za-z]',g) else g)
   if j<len(names):rebuilt.append(names[j][1])
  outputs[i]=' '.join(rebuilt)
 result=['']*len(lines)
 for (i,original),out,(names,_) in zip(chunks,outputs,plans):
  out=normalize(out)
  if not out or any(v not in out for _,v in names):out=original
  result[i]+=' '+out
 return [s.strip() for s in result]

def layout(xml,title):
 parts=[];heads=[]
 def key(s):return re.sub(r'[\W_]+','',unicodedata.normalize('NFC',s).casefold())
 excluded={key(title)}
 for e in ET.fromstring(xml).iter():
  if e.tag not in ('head','p','item','quote'):continue
  if any(n.tag in ('head','p','item','quote') for n in list(e)):continue
  s=' '.join(''.join(e.itertext()).split())
  # Some publishers mark a section with a fully bold paragraph.
  bold=''.join(''.join(n.itertext()) for n in e.iter('hi') if n.get('rend') in ('#b','bold','#bold'))
  heading=e.tag=='head' or (e.tag=='p' and len(s)<=125 and bool(bold) and key(bold)==key(s))
  if len(s)<(2 if heading else 10) or key(s) in excluded or re.match(r'^(Sign up|Subscribe|Read more|Xem thêm|Đọc thêm|Advertisement|Follow us|Related articles|Quảng cáo|Click here|Skip to|[\w ]{1,20} photo:)',s,re.I):continue
  if heading:heads.append(len(parts))
  parts.append(s);excluded.add(key(s))
 return parts,heads
