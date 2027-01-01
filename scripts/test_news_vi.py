from news_vi import translate, layout, entities
import re
def sample(strings):
 return [s.replace("published", "công bố").replace("at", "tại") for s in strings]
def broken(strings):
 return [re.sub("87320[1-9]", "",v) for v in sample(strings)]
tests = [('Rose Parade at California', ['Rose Parade','California']),('Apple published iPhone at New York', ['Apple','iPhone','New York']),("Seyi Vibez and Alexandr Wang",["Seyi Vibez","Alexandr Wang"]), ('CISA at VMware vCenter and PaperCut', ['CISA','VMware vCenter','PaperCut']),('OpenAI and ChatGPT at Citrix NetScaler',['OpenAI','ChatGPT','Citrix NetScaler']),('Elon Musk and Bill Gates. Microsoft and Google DeepMind.', ['Elon Musk','Bill Gates','Microsoft','Google DeepMind']),('','')]
for model in (sample,broken):
 for t,(original,names) in zip(translate([x[0] for x in tests],model),tests):
  assert all(name in t for name in names) and not re.search('87320',t), t
p,h=layout('<doc><main><head>Title</head><p>First article paragraph</p><head>Subheading</head><p>Last article paragraph</p></main></doc>','Title')
assert h==[1] and len(p)==3
print('14 translation cases and XML headings passed')

p,h=layout('<doc><main><head>Title</head><head>Ghost of Yōtei Legends PS5</head><p>First article paragraph</p><p><hi rend="#b">Kena | PS5, PS4</hi></p><p><hi rend="#b">Text</hi> and details.</p><head>AI</head><p>More information</p></main></doc>','Title')
assert h==[0,2,4] and len(p)==6 and p[3]=='Text and details.', (p,h)
print('Game and news layout OK')

for model in (sample,broken):
 result=translate(["Kena: Bridge of Spirits at PlayStation Plus","Ghost of Yōtei Legends published patch notes","Jensen Huang at Microsoft Azure","Sam Altman published data center"],model)
 assert "Kena: Bridge of Spirits" in result[0] and "PlayStation Plus" in result[0]
 assert "Ghost of Yōtei Legends" in result[1] and "ghi chú bản cập nhật" in result[1]
 assert "Jensen Huang" in result[2] and "Microsoft Azure" in result[2]
 assert "trung tâm dữ liệu" in result[3]
print("Names and glossary OK")
