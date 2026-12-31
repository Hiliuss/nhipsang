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
data=json.loads(FILE.read_text())
old={x['url']:x for x in json.loads(Path('previous.json').read_text())['articles']} if Path('previous.json').exists() else {}
def english(a):return a.get('vi',a['source'] not in ('BBC News','The Hacker News'))==False
def init():
 folder=Path.home()/'.cache/nhip-vi'
 model=folder/'translate-en_vi-1_9'
 if not (model/'model/model.bin').is_file():
  folder.mkdir(exist_ok=True,parents=True)
  archive=folder/'language.zip'
  try:urllib.request.urlretrieve('https://huggingface.co/TiberiuCristianLeon/Argostranslate/resolve/0fbbd0e16e6b24c56685217b8a0b3bbffc9775c7/en_vi.argosmodel',archive)
  except OSError:urllib.request.urlretrieve('https://argos-net.com/v1/translate-en_vi-1_9.argosmodel',archive)
  assert hashlib.sha256(archive.read_bytes()).hexdigest()=='86957101aa4099aa9a1a7492e41987d938d3cf0fdaf4fb684c0797a9d567dd16'
  zipfile.ZipFile(archive).extractall(folder)
  archive.unlink()
 return sentencepiece.SentencePieceProcessor(model_file=str(model/'sentencepiece.model')),ctranslate2.Translator(str(model/'model'),device='cpu',compute_type='int8',intra_threads=min(4,os.cpu_count() or 2))
def translate(lines):
 tokens=[];indices=[]
 for i,s in enumerate(lines):
  for phrase in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9“"])',s):
   ids=sp.encode(phrase,out_type=str)
   while ids:
    n=len(ids) if len(ids)<=150 else next((j for j in range(149,80,-1) if ids[j].startswith('▁')),150)
    tokens.append(ids[:n]);indices.append(i);ids=ids[n:]
 result=['']*len(lines)
 if tokens:
  batch=mt.translate_batch(tokens,max_batch_size=768,batch_type='tokens',beam_size=2,max_decoding_length=220,no_repeat_ngram_size=5)
  for i,t in zip(indices,batch):
   result[i]+=' '+sp.decode(t.hypotheses[0])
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
  text=trafilatura.extract(page,include_comments=False,include_tables=False,include_links=False,favor_precision=True,output_format='txt') or ''
  parts=[]
  for part in text.splitlines():
   s=' '.join(part.split())
   if len(s)<18 or s==a['title'] or s in parts or re.match(r'^(Sign up|Subscribe|Read more|Xem thêm|Đọc thêm|Advertisement|Follow us|Related articles|Quảng cáo|Click here|Skip to|[\w ]{1,20} photo:)',s,re.I):continue
   parts.append(s)
  return parts if sum(map(len,parts))>260 else []
 except Exception:return []
def protect(a,parts):
 key=secrets.token_bytes(32)
 nonce=secrets.token_bytes(12)
 wrap=PUBLIC.encrypt(key,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
 body=json.dumps(dict(url=a['url'],parts=parts),ensure_ascii=False).encode()
 blob=wrap+nonce+AESGCM(key).encrypt(nonce,body,None)
 token=hashlib.sha256(blob).hexdigest()
 (ROOT/(token+'.bin')).write_bytes(blob)
 a['reader']=token
def process():
 global sp,mt
 rows=data['articles']
 todo=[]
 for a in rows:
  b=old.get(a['url'],{})
  if a['title']==b.get('title') and a['summary']==b.get('summary'):
   for k in ['reader','titleVi','summaryVi']:
    if b.get(k):a[k]=b[k]
  if not a.get('reader') or not (ROOT/(a['reader']+'.bin')).is_file():todo.append(a)
 en=[a for a in rows if english(a) and not a.get('titleVi')]
 with cf.ThreadPoolExecutor(10) as pool:
  jobs={pool.submit(fetch,a):a for a in todo}
  if en or any(english(a) for a in todo):
   sp,mt=init()
   print('Model ready',len(en),flush=True)
   texts=translate([s for a in en for s in (a['title'],a['summary'])])
   for i,a in enumerate(en):a['titleVi'],a['summaryVi']=texts[2*i:2*i+2]
   print('Headlines translated',flush=True)
  for i,j in enumerate(cf.as_completed(jobs)):
   a=jobs[j];parts=j.result()
   if parts:
    if english(a):parts=translate(parts)
    protect(a,parts)
   if i%20==0:print('Processed',i+1,'of',len(todo),flush=True)
 keep={a.get('reader') for a in rows}
 for f in ROOT.glob('*.bin'):
  if f.stem not in keep:f.unlink()
 print('Coverage',len(rows),sum(english(a) for a in rows),sum(bool(a.get('titleVi')) for a in rows),sum(bool(a.get('reader')) for a in rows))
 FILE.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
process()
