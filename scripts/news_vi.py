"""Editorial safeguards for the news desk. Originals stay inside the owner-only reader."""
import json,re,unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET

EDITS=json.loads(Path(__file__).with_name('news_edits.json').read_text(encoding='utf8'))
ENGINE='nllb-names-v4'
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
terms="""MassivelyOP|ProjectDiscovery|Nuclei|Foxit|Zapier|East Village|Havana|Crans-Montana|Microsoft Entra|Will Grant|Al Jazeera|Al-Tayeb Hassan|Andrew Mountbatten Windsor|New Mexico|Epstein|Gedaref|Rose Parade|Tournament of Roses|The New York Times|The Washington Post|The Guardian|Wall Street Journal|The Hacker News|Google DeepMind|Google Cloud|Google Play|Gemini 4|OpenAI|Anthropic|ChatGPT|Microsoft|Windows|Apple|Amazon|Android|Facebook|YouTube|Meta AI|Meta|Google|TikTok|iPhone|WhatsApp|Instagram|Chrome|Disney|Netflix|Tesla|GitHub|Cloudflare|Nvidia|NVIDIA|Citrix NetScaler|Trellix HX Console|Trellix HX|VMware vCenter|PaperCut NG|PaperCut|SOCRadar|Zoho|HaloPSA|Halo2Shell|Alexandr Wang|Seyi Vibez|Elon Musk|Donald Trump|Taylor Swift|Bill Gates|Tim Cook|Zelensky|Liverpool|Manchester United|Manchester City|Real Madrid|Arsenal|Chelsea|Sussex|Kashmir|California|New York|New Jersey|Los Angeles|San Francisco|Washington|London|Northern Ireland|United Kingdom""".split('|')
terms += """Ghost of Yōtei Legends|Ghost of Yōtei|Ghost of Yotei|Kena: Bridge of Spirits|Kena|PlayStation Plus|PlayStation|Xbox Game Pass|Game Pass|Xbox|Nintendo Switch 2|Nintendo Switch|Nintendo|Steam Deck|Steam|Epic Games Store|Epic Games|Valve|Bungie|Rockstar Games|Square Enix|Bandai Namco|Riot Games|League of Legends|League of Legends: Wild Rift|Counter-Strike 2|Dota 2|The Legend of Zelda|Elden Ring|Dark Souls|God of War|World of Warcraft|Final Fantasy|Grand Theft Auto|Call of Duty|Path of Exile|Hollow Knight|Stardew Valley|Baldur’s Gate 3|Baldur's Gate 3|Overwatch|Fortnite|Roblox|Minecraft|Unreal Engine|Team Liquid|Team Spirit|Team Falcons|Faker|Marvel Rivals|The Last of Us|Death Stranding|Apple Intelligence|Gemini|Google Gemini|Claude Code|Claude|DeepSeek|Amazon Web Services|Microsoft Azure|Azure|Google Workspace|Microsoft 365|CrowdStrike|Palo Alto Networks|Cisco|GitLab|GitHub Copilot|Copilot|SpaceX|Blue Origin|Reuters|Bloomberg|White House|Wall Street|Silicon Valley|Sam Altman|Lisa Su|Jensen Huang|Satya Nadella|Mark Zuckerberg|Warren Buffett|Sundar Pichai|Bitcoin|Ethereum|Solana|DeFiLlama|Coinbase|BlackRock|Binance|CoinGecko|CoinMarketCap|Nasdaq|S&P 500""".split('|')
# Only protect phrases with an unambiguous meaning in this context.
glossary={
 'open interest':'giá trị vị thế mở','funding rate':'tỷ lệ phí funding','spot trading':'giao dịch giao ngay',
 'trading volume':'khối lượng giao dịch','market capitalization':'vốn hóa thị trường',
 'on-chain':'on-chain','data centers':'trung tâm dữ liệu','data center':'trung tâm dữ liệu',
 'security patches':'bản vá bảo mật','security patch':'bản vá bảo mật','data breach':'vụ rò rỉ dữ liệu',
 'cloud computing':'điện toán đám mây','supply chain':'chuỗi cung ứng','early access':'truy cập sớm',
 'patch notes':'ghi chú bản cập nhật','release date':'ngày phát hành','open world':'thế giới mở',
 'earnings report':'báo cáo kết quả kinh doanh','interest rates':'lãi suất'
}
phrases=re.compile(r'(?<!\w)(?:'+'|'.join(map(re.escape,glossary))+r')(?!\w)',re.I)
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
 for m in known.finditer(s):mark(*m.span())
 if doc is not None:
  for e in doc.ents:
   if e.label_ in ('PERSON','PRODUCT','ORG','WORK_OF_ART','EVENT','FAC','LOC','GPE') and len(e.text.split())<=5 and not re.search(r'\b(?:of|to|and|on|for|from|in|after|before|with|at|the)\b',e.text.lstrip(' ').removeprefix('the ')) and not any(z in e.text for z in ('\n',',',':')):
    mark(e.start_char,e.end_char)
 for m in special.finditer(s):mark(*m.span())
 for m in phrases.finditer(s):
  a,b=m.span()
  if not any(l<b and a<r for l,r in ranges):ranges.append((a,b))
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
   items.append((key,glossary.get(s[a:b].lower(),s[a:b])))
   gap=s[cursor:a]
   strings.append(gap);msg+=gap+key;cursor=b
  strings.append(s[cursor:])
  masked.append(msg+s[cursor:]);plans.append((items,strings))
 outputs=model(masked)
 missing=[];pieces=[]
 for i,(names,gaps) in enumerate(plans):
  translated=outputs[i]
  for key,_ in names:
   # NLLB can group digits with thin spaces or decimal separators.
   translated=re.sub(r'(?<!\d)' + r'[\s.,]*'.join(key) + r'(?!\d)',key,translated)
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
  if out and original[:1].isupper() and out[:1].islower() and not any(out.startswith(v) for _,v in names):out=out[:1].upper()+out[1:]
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
