"""Prepare Vietnamese headlines and owner-only reading files for public feeds."""
import concurrent.futures as cf,hashlib,json,sys,os,re,secrets,urllib.request,urllib.parse,zipfile,base64,time,threading
from pathlib import Path
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import trafilatura,ctranslate2,sentencepiece
PUBLIC=serialization.load_pem_public_key(b"""-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAs2x723Y2uAyYGB3piGin
h45DHWAl59XcP74GilKvE238kWqRkux4+L3ZijWrlnOH35YEe4ZyIal3fGdSUKcu
5azBkdaD07Q0CHmhrkwRukBLvZkkPDJBXLNa65OiUobpzh6vKrVtUUwPWHsbifh2
Pjb8SsmCHcgIpNXW2P7DBEyarb1AeU5+UrxVwbBivmN4f4J37ZZlOKoirYbsapzA
2c+8+AlwJi41tddTXMwvG2c6YAJ7drs8sRrE3y5Y1LjqMK+dSwsWkW9VWrdU2x6M
q/xNFK8u9I7KpFUSsYEiAx4TvDa2fZTajqwnAXH/sJVtjYHH9LOZremT8z4KWU3z
X3OZBgG6mggPU9Hs7KsO9Xbbl8/rTLn/0g+wz8J4BxDoutvvp+0ZNTH2qEsisEYs
9YBoDuODq1WAMNATsQJIZGg78emgL8HC1czprQ1sPlkpto5rArgzE6bwrYozQ/rk
m/crHc4Ax7QZuArG4OoT8LW/aItWWpggttCsmHpA6PzhAgMBAAE=
-----END PUBLIC KEY-----
""")
ROOT=Path('reader')/sys.argv[1]
ROOT.mkdir(parents=True,exist_ok=True)
FILE=Path(sys.argv[1]+'.json')
news=sys.argv[1]=='news'
import news_vi as editor
from illustrations import illustrations
engine=editor.ENGINE
data=json.loads(FILE.read_text())
old={x['url']:x for x in json.loads(Path('previous.json').read_text())['articles']} if Path('previous.json').exists() else {}
def english(a):return a.get('vi',a['source'] not in ('BBC News','The Hacker News'))==False
def init():
 model=Path.home()/'.cache/nhip-vi/nllb'
 model.mkdir(exist_ok=True,parents=True)
 for f in ('model.bin','sentencepiece.bpe.model','shared_vocabulary.json','config.json'):
  path=model/f
  if not path.is_file():
   url='https://huggingface.co/skywood/nllb-200-distilled-600M-ct2-int8/resolve/e114450981f0bf7792f2d00fe81a4d3c1ce05695/'+f
   urllib.request.urlretrieve(url,path.with_suffix('.download'))
   path.with_suffix('.download').replace(path)
 return sentencepiece.SentencePieceProcessor(model_file=str(model/'sentencepiece.bpe.model')),ctranslate2.Translator(str(model),device='cpu',compute_type='int8',intra_threads=min(4,os.cpu_count() or 2))
def translate(lines,beam=1):
 tokens=[];indices=[]
 for i,s in enumerate(lines):
  for phrase in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9“"])',s):
   ids=sp.encode(phrase,out_type=str)
   while ids:
    n=len(ids) if len(ids)<=150 else next((j for j in range(149,80,-1) if ids[j].startswith('▁')),150)
    tokens.append(['eng_Latn']+ids[:n]+['</s>']);indices.append(i);ids=ids[n:]
 result=['']*len(lines)
 if tokens:
  batch=mt.translate_batch(tokens,target_prefix=[['vie_Latn'] for _ in tokens],max_batch_size=1200,batch_type='tokens',beam_size=beam,max_decoding_length=220,no_repeat_ngram_size=5)
  for i,t in zip(indices,batch):
   result[i]+=' '+sp.decode(t.hypotheses[0][1:]).replace('▁',' ').strip()
 return [s.strip() for s in result]
ALLOWED='vnexpress.net tuoitre.vn thanhnien.vn dantri.com.vn bbc.com bbc.co.uk thehackernews.com gamek.vn xemgame.com playstation.com xbox.com gematsu.com nintendolife.com rockpapershotgun.com gamesindustry.biz gamedeveloper.com esportsinsider.com massivelyop.com pocketgamer.com indiegamesplus.com pcgamer.com'.split()
def host(url):
 u=urllib.parse.urlsplit(url)
 if u.scheme!='https' or u.port not in (None,443) or not any(u.hostname==h or u.hostname.endswith('.'+h) for h in ALLOWED):raise ValueError('not publisher')
 return u.hostname
class Safe(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  host(newurl)
  return super().redirect_request(req,fp,code,msg,headers,newurl)
locks={};guard=threading.Lock()
def fetch(a):
 try:
  name=host(a['url'])
  with guard:lock=locks.setdefault(name,threading.Semaphore(2))
  with lock:
   with urllib.request.build_opener(Safe).open(urllib.request.Request(a['url'],headers={'User-Agent':'NhipSang RSS reader/1.0'}),timeout=9) as r:
    if r.headers.get_content_type()!='text/html':return []
    page=r.read(3500000)
   time.sleep(.35)
  try:
   xml=trafilatura.extract(page,include_comments=False,include_tables=False,include_links=False,include_formatting=True,favor_precision=False,output_format='xml')
   if xml:
    parts,heads=editor.layout(xml,a['title'])
    if sum(map(len,parts))>190:return (parts,heads,illustrations(page,a,parts))
  except (ValueError,editor.ET.ParseError):
   pass
  text=trafilatura.extract(page,include_comments=False,include_tables=False,include_links=False,favor_precision=False,output_format='txt') or ''
  parts=[]
  for part in text.splitlines():
   s=' '.join(part.split())
   if len(s)<10 or s==a['title'] or s in parts or re.match(r'^(Sign up|Subscribe|Read more|Xem thêm|Đọc thêm|Advertisement|Follow us|Related articles|Quảng cáo|Click here|Skip to|[\w ]{1,20} photo:)',s,re.I):continue
   parts.append(s)
  return (parts,[],illustrations(page,a,parts)) if sum(map(len,parts))>190 else []
 except Exception:return []
def protect(a,parts,**extra):
 key=secrets.token_bytes(32)
 nonce=secrets.token_bytes(12)
 wrap=PUBLIC.encrypt(key,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
 body=json.dumps(dict(url=a['url'],parts=parts,**extra),ensure_ascii=False).encode()
 blob=wrap+nonce+AESGCM(key).encrypt(nonce,body,None)
 token=hashlib.sha256(blob).hexdigest()
 (ROOT/(token+'.bin')).write_bytes(blob)
 a['reader']=token
def process():
 global sp,mt
 rows=data['articles']
 photo_count=0;illustrated=0
 todo=[];upgrade=[];refresh=[]
 for a in rows:
  b=old.get(a['url'],{})
  if english(a) and (a['title']!=b.get('title') or a['summary']!=b.get('summary')):
   for k in ('reader','titleVi','summaryVi'):a.pop(k,None)
   b={}
  if a['title']==b.get('title') and a['summary']==b.get('summary'):
   for k in ['reader','titleVi','summaryVi','engine','bodyEngine','layout','editedTitle']:
    if b.get(k):a[k]=b[k]
  if english(a) and a.get('engine')!=engine:
   for k in ('titleVi','summaryVi','editedTitle'):a.pop(k,None)
  if not a.get('reader') or not (ROOT/(a['reader']+'.bin')).is_file():todo.append(a)
  elif a.get('layout')!=3:upgrade.append(a)
  elif english(a) and a.get('bodyEngine')!=engine:refresh.append(a)
 # Keep existing readable copies until the replacement has been extracted.
 todo.extend(upgrade[:18])
 todo.extend(refresh[:10])
 en=[a for a in rows if english(a) and not a.get('titleVi')]
 with cf.ThreadPoolExecutor(10) as pool:
  jobs={pool.submit(fetch,a):a for a in todo}
  if en or any(english(a) for a in todo):
   sp,mt=init()
   print('Model ready',len(en),flush=True)
   editor.start()
   lines=[s for a in en for s in (a['title'],a['summary'])]
   texts=editor.translate(lines,lambda x:translate(x,3))
   for i,a in enumerate(en):
    a['titleVi'],a['summaryVi']=texts[2*i:2*i+2];a['engine']=engine
   print('Headlines translated',flush=True)
  for i,j in enumerate(cf.as_completed(jobs)):
   a=jobs[j];parts=j.result()
   if parts:
    parts,heads,pictures=parts
    photo_count+=len(pictures)
    illustrated+=int(bool(pictures))
    extra={'headings':heads,'pictures':pictures}
    a['layout']=3
    if english(a):
     extra['originals']=parts
     parts=editor.translate(parts,translate)
     a['bodyEngine']=engine
    protect(a,parts,**extra)
   if i%20==0:print('Processed',i+1,'of',len(todo),flush=True)
 if news:
  for a in rows:
   edit=editor.EDITS.get(a['title'])
   if edit and english(a):
    a.update(titleVi=edit['vi'],editedTitle=True)
    if edit['summary']==a['summary']:a['summaryVi']=edit['lead']
 keep={a.get('reader') for a in rows+list(old.values())}
 for f in ROOT.glob('*.bin'):
  if f.stem not in keep:f.unlink()
 if news:print('New layout',sum(a.get('layout')==3 for a in rows),'bilingual',sum(english(a) and a.get('layout')==3 for a in rows))
 print('Inline photos',photo_count,'across',illustrated,'newly processed stories')
 print('Coverage',len(rows),sum(english(a) for a in rows),sum(bool(a.get('titleVi')) for a in rows),sum(bool(a.get('reader')) for a in rows))
 FILE.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
process()
