import fs from 'node:fs'
const now=new Date(), vn=new Date(+now+25200000).toISOString().slice(0,10), date=vn.split('-').reverse().join('/')
async function get(url){
 for(let i=0;i<2;i++)try{
  const r=await fetch(url,{headers:{'User-Agent':'Mozilla/5.0 (compatible; NhipSang/1.0)'},signal:AbortSignal.timeout(11000)})
  if(!r.ok)throw Error(String(r.status))
  return await r.json()
 }catch(e){if(i)console.warn(url,e.message);else await new Promise(r=>setTimeout(r,1400))}
}
const out={at:now.toISOString()}, old=fs.existsSync('market.json')?JSON.parse(fs.readFileSync('market.json')):{}
async function job(k,f){
 try{const data=await f();if(data?.length){out[k]={at:out.at,data};return}}catch(e){console.warn(k,e.message)}
 console.warn('Unavailable',k)
 if(old[k])out[k]=old[k]
}

const equities={MSFT:['Microsoft',789019],NVDA:['NVIDIA',1045810],AAPL:['Apple',320193],GOOGL:['Alphabet',1652044],AMZN:['Amazon',1018724],META:['Meta Platforms',1326801],JPM:['JPMorgan',19617],V:['Visa',1403161],XOM:['Exxon Mobil',34088],JNJ:['Johnson & Johnson',200406],COST:['Costco',909832],BRK_B:['Berkshire Hathaway',1067983],SPY:['S&P 500 ETF'],QQQ:['Nasdaq 100 ETF'],IEF:['Trái phiếu Mỹ 7–10 năm'],GLD:['Vàng SPDR']}
async function america(){
 const result=[]
 for(const [key,[name,cik]] of Object.entries(equities)){
 const code=key.replace('_','-')
 try{
 const q=(await get('https://query1.finance.yahoo.com/v8/finance/chart/'+code+'?interval=1d&range=3mo'))?.chart?.result?.[0]
 if(!q)continue
 const line=q.indicators.quote[0].close.filter(v=>v>0).slice(-21).map(v=>+v.toFixed(4))
 if(line.length<21)continue
 const price=line.at(-1),row={dates:q.timestamp.filter((t,i)=>q.indicators.quote[0].close[i]>0).slice(-21).map(t=>new Date(t*1000).toISOString().slice(0,10)),code,name,price,p:(price/line.at(-2)-1)*100,month:(price/line[0]-1)*100,line,at:new Date(q.meta.regularMarketTime*1000).toISOString(),cik}
 result.push(row)
 if(!cik||!process.env.SEC_USER_AGENT)continue
 const r=await fetch('https://data.sec.gov/api/xbrl/companyfacts/CIK'+String(cik).padStart(10,'0')+'.json',{headers:{'User-Agent':process.env.SEC_USER_AGENT},signal:AbortSignal.timeout(8500)})
 if(!r.ok)continue
 const facts=(await r.json()).facts['us-gaap']
 const profits=(facts.NetIncomeLoss?.units.USD||[]).filter(t=>['10-Q','10-K'].includes(t.form)&&t.start&&t.end&&t.filed<=vn&&(Date.parse(t.end)-Date.parse(t.start))/864e5>=80&&(Date.parse(t.end)-Date.parse(t.start))/864e5<=100).sort((a,b)=>b.end.localeCompare(a.end)||b.filed.localeCompare(a.filed))
 const f=profits[0]
 if(!f)continue
 const last=profits.find(t=>Math.abs((Date.parse(f.end)-Date.parse(t.end))/864e5-365)<10)
 Object.assign(row,{net:f.val,end:f.end,filed:f.filed,acc:f.accn,yoy:last?.val>0?(f.val/last.val-1)*100:null})
 for(const prop of ['RevenueFromContractWithCustomerExcludingAssessedTax','Revenues','SalesRevenueNet']){
 const rev=facts[prop]?.units.USD?.find(t=>t.start===f.start&&t.end===f.end&&t.accn===f.accn)
 if(rev){row.rev=rev.val;break}
 }
 }catch(e){console.warn(code,e.message)}
 }
 return result
}
async function enrichVN(rows){
 const base='https://api-finfo.vndirect.com.vn/v4/',codes=rows.map(x=>x.code).join(',')
 const prices=(await get(base+'stock_prices?sort=date:desc&q=code:'+codes+'&size=690'))?.data||[]
 const ratios=(await get(base+'ratios?q=code:'+codes+'~itemCode:51006,51012&sort=reportDate:desc&size=120'))?.data||[]
 for(const x of rows){
 const hist=prices.filter(t=>t.code===x.code&&t.date<x.date&&t.adClose>0).slice(0,20)
 if(hist.length===20){
 x.line=[...hist.reverse().map(t=>t.adClose*1000),x.price]
 x.dates=[...hist.map(t=>t.date),x.date]
 x.turnover=hist.map(t=>t.nmValue).concat(x.val)
 x.month=(x.price/x.line[0]-1)*100
 const mean=hist.reduce((v,t)=>v+t.nmVolume,0)/20
 if(mean>0)x.relative=x.vol/mean
 }
 for(const [k,id] of [['pe','PRICE_TO_EARNINGS'],['pb','PRICE_TO_BOOK']]){
 const f=ratios.find(t=>t.code===x.code&&t.ratioCode===id&&t.reportDate<=x.date)
 if(f){x[k]=f.value;x[k+'Date']=f.reportDate}
 }
 }
 return rows
}
async function moreChains(items){
 const stable=(await get('https://stablecoins.llama.fi/stablecoins?includePrices=true'))?.peggedAssets||[]
 const protocols=await get('https://api.llama.fi/protocols')
 for(const x of items){
 const token=stable.find(t=>t.gecko_id===x.id&&t.symbol.toUpperCase()===x.code)
 if(token){
 const id=token.pegType,val=token.circulating?.[id],base=token.circulatingPrevWeek?.[id]
 if(val>0)x.supply={val,change:base>0?(val/base-1)*100:null,networks:Object.keys(token.chainCirculating||{}).length}
 }
 const protocol=protocols?.filter(t=>t.gecko_id===x.id&&t.symbol?.toUpperCase()===x.code&&t.tvl>0&&t.category!=='CEX').sort((a,b)=>b.tvl-a.tvl)[0]
 if(protocol)x.protocol={slug:protocol.slug,name:protocol.name,tvl:protocol.tvl,delta:protocol.change_7d}
 }
 return items
}
async function feeds(){
 const entries=[]
 const sources=[['VnExpress','https://vnexpress.net/rss/kinh-doanh.rss',true],['Tuổi Trẻ','https://tuoitre.vn/rss/kinh-doanh.rss',true],['VnExpress','https://vnexpress.net/rss/tin-moi-nhat.rss'],['Tuổi Trẻ','https://tuoitre.vn/rss/tin-moi-nhat.rss'],['The Hacker News','https://feeds.feedburner.com/TheHackersNews'],['CNBC','https://www.cnbc.com/id/10000664/device/rss/rss.html',true],['VnExpress','https://vnexpress.net/rss/the-gioi.rss'],['VnExpress','https://vnexpress.net/rss/so-hoa.rss']]
 await Promise.all(sources.map(async([source,url,finance])=>{
 try{
 const xml=await(await fetch(url,{signal:AbortSignal.timeout(8500)})).text()
 const decode=s=>s?.replace(/<!\[CDATA\[|\]\]>/g,'').replaceAll('&amp;','&').replaceAll('&apos;',"'").replaceAll('&#39;',"'").replaceAll('&quot;','"').trim()
 for(const [str] of xml.matchAll(/<item>[\s\S]*?<\/item>/gi)){
 const title=decode(str.match(/<title>(.*?)<\/title>/s)?.[1]),url=decode(str.match(/<link>(.*?)<\/link>/s)?.[1])
 const image=decode(str.match(/<(?:enclosure|media:thumbnail|media:content|img)\s[^>]*?(?:src|url)=["'](https:[^"']+)["']/i)?.[1])
 const time=decode(str.match(/<pubDate>(.*?)<\/pubDate>/)?.[1])?.replace(/\s/g,' ')
 const at=Date.parse(source==='Tuổi Trẻ'?time+' GMT+0700':time)
 if(!title||!url?.startsWith('https://')||!Number.isFinite(at)||at>+now+60000||now-at>7*86400000||(!image&&!finance))continue
 const summary=finance&&source!=='CNBC'?decode(str.match(/<description>(.*?)<\/description>/s)?.[1])?.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').trim().slice(0,450):undefined
 entries.push({title,url,summary,image,source,finance,at:new Date(at).toISOString()})
 }
 }catch(e){console.log(source,e.message)}
 }))
 return entries.sort((a,b)=>b.at.localeCompare(a.at)).filter((x,i,a)=>a.findIndex(y=>x.url===y.url)===i)
}

async function indices(){
 const rows=(await get('https://api-finfo.vndirect.com.vn/v4/vnmarket_prices?sort=date:desc&q=code:VNINDEX,VN30,HNX&size=65')).data
 return ['VNINDEX','VN30','HNX'].flatMap(code=>{
 const series=rows.filter(x=>x.code===code&&x.close>0)
 if(!series.length)return []
 const {date,time,close,change,pctChange,advances,noChange,declines,nmValue}=series[0]
 return [{code,date,time,close,change,pctChange,advances,noChange,declines,nmValue,dates:series.slice(0,20).reverse().map(x=>x.date),line:series.slice(0,20).reverse().map(x=>x.close)}]
 })
}
async function vn30Snapshot(){
 const live=await stocks().catch(()=>[])
 if(live.length===30&&live.every(t=>t.date===vn))return enrichVN(live)
 const saved=old.stocks?.data||[]
 const universe=live.length===30?live:saved
 if(universe.length!==30)return []
 const codes=universe.map(t=>t.code).join(',')
 const base='https://api-finfo.vndirect.com.vn/v4/'
 const p=await get(base+'stock_prices?q=code:'+codes+'&sort=date:desc&size=90')
 const rows=p?.data||[]
 const date=rows[0]?.date
 if(!date||date>vn||date<(live.length===30?live[0].date:saved[0]?.date)||date===saved[0]?.date&&saved[0]?.source!=='VNDIRECT')return live.length===30?enrichVN(live):[]
 const quotes=[]
 for(const x of universe){
  const t=rows.find(t=>t.code===x.code&&t.date===date)
  if(!(t?.close>0&&t.nmVolume>0&&t.nmValue>0&&Number.isFinite(t.pctChange)))continue
  const price=t.close*1000,avg=t.nmValue/t.nmVolume
  if(avg/price<.83||avg/price>1.18)continue
  const net=null
  quotes.push({code:x.code,name:x.name,source:'VNDIRECT',date,price,p:t.pctChange,vol:t.nmVolume,val:t.nmValue,avg,net})
 }
 console.log('VNDIRECT checked',quotes.length)
 if(quotes.length===30){
  const deadline=Date.now()+65000
  for(const x of quotes){
   if(Date.now()>deadline)break
   const a=(await get('https://cafef.vn/du-lieu/Ajax/PageNew/DataHistory/GDKhoiNgoai.ashx?Symbol='+x.code+'&PageIndex=1&PageSize=5'))?.Data?.Data
   if(!Array.isArray(a))break
   const valid=a.filter(t=>/^\d{2}\/\d{2}\/\d{4}$/.test(t.Ngay)&&[t.GtMua,t.GtBan,t.GTDGRong].every(Number.isFinite)&&Math.abs(t.GtMua-t.GtBan-t.GTDGRong)<1)
   x.flows=valid.map(t=>({date:t.Ngay.split('/').reverse().join('-'),net:t.GTDGRong,buy:t.GtMua,sell:t.GtBan})).filter(t=>t.date<=date).sort((a,b)=>b.date.localeCompare(a.date))
   if(x.flows[0]?.date===date){
    x.net=x.flows[0].net;x.flowSource='CafeF'
   }
   await new Promise(r=>setTimeout(r,360))
  }
  return enrichVN(quotes.sort((a,b)=>b.p-a.p))
 }
 return live.length===30?enrichVN(live):[]
}
async function stocks(){
 const rows=(await get('https://iboard-query.ssi.com.vn/stock/group/VN30')).data
 return rows.filter(x=>x.matchedPrice>0&&Number.isFinite(x.priceChangePercent)&&x.tradingDate).map(x=>({
 code:x.stockSymbol,name:x.companyNameVi,date:x.tradingDate.replace(/(....)(..)(..)/,'$1-$2-$3'),price:x.matchedPrice,p:x.priceChangePercent,vol:x.nmTotalTradedQty,val:x.nmTotalTradedValue,net:[x.buyForeignValue,x.sellForeignValue].every(Number.isFinite)?x.buyForeignValue-x.sellForeignValue:null,avg:x.avgPrice
 })).sort((a,b)=>b.p-a.p)
}
async function coins(){
 const list=await get('https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=100&page=1&sparkline=false&price_change_percentage=24h,7d')
 const chains=await get('https://api.llama.fi/v2/chains')
 const items=list.filter(x=>x.market_cap_rank>0&&x.market_cap_rank<=100&&x.current_price>0).map(x=>({
 id:x.id,code:x.symbol.toUpperCase(),rank:x.market_cap_rank,price:x.current_price,low24:x.low_24h,high24:x.high_24h,cap:x.market_cap,day:x.price_change_percentage_24h_in_currency,week:x.price_change_percentage_7d_in_currency,vol:x.total_volume,at:x.last_updated
 }))
 if(items.length<90)throw Error('Incomplete ranking')
 const queue=items.map(x=>[x,chains?.filter(c=>c.gecko_id===x.id&&c.tokenSymbol?.toUpperCase()===x.code&&c.tvl>1e7).sort((a,b)=>b.tvl-a.tvl)[0]?.name]).filter(x=>x[1])
 await Promise.all(Array.from({length:3},async()=>{
 while(queue.length){
 const [x,name]=queue.shift(), slug=encodeURIComponent(name)
 const history=await get('https://api.llama.fi/v2/historicalChainTvl/'+slug)
 const last=history?.at(-1),prior=history?.find(y=>y.date===last.date-604800)
 if(!(last?.tvl>0&&prior?.tvl>0))continue
 Object.assign(x,{name,tvl:last.tvl,delta:(last.tvl/prior.tvl-1)*100,td:new Date(last.date*1000).toISOString().slice(0,10)})
 }
 }))
 for(const x of items.filter(x=>x.name&&x.delta>0&&x.week>0&&x.vol>=50000000).sort((a,b)=>b.vol-a.vol).slice(0,4)){
 const d=await get('https://api.llama.fi/overview/dexs/'+encodeURIComponent(x.name)+'?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true')
 if(d?.total24h>0)x.dex=d.total24h
 }
 return items
}
const symbols={'^GSPC':'S&P 500','^IXIC':'Nasdaq','^DJI':'Dow Jones','^N225':'Nikkei 225','^HSI':'Hang Seng','^KS11':'KOSPI','BZ=F':'Brent · USD/thùng','^TNX':'Mỹ 10 năm · %','GC=F':'Vàng · USD/oz'}
async function world(){
 const rows=[]
 for(const [id,name] of Object.entries(symbols)){
 const r=(await get('https://query1.finance.yahoo.com/v8/finance/chart/'+encodeURIComponent(id)+'?interval=1d&range=1mo'))?.chart?.result?.[0]
 if(!r)continue
 const line=r.indicators.quote[0].close.filter(Number.isFinite).slice(-20)
 if(line.length<2)continue
 rows.push({dates:r.timestamp.filter((t,i)=>Number.isFinite(r.indicators.quote[0].close[i])).slice(-20).map(t=>new Date(t*1000).toISOString().slice(0,10)),id,name,line,price:line.at(-1),p:(line.at(-1)/line.at(-2)-1)*100,at:new Date(r.meta.regularMarketTime*1000).toISOString()})
 }
 return rows
}
await Promise.all([job('indices',indices),job('stocks',vn30Snapshot),job('coins',()=>coins().then(moreChains)),job('us',america),job('press',feeds),job('world',world),
job('gold',async()=>{const a=await get('https://edge-api.pnj.io/ecom-frontend/v1/get-gold-price'),s=a.data.find(x=>x.masp==='SJC');return s?.giamua>0&&s.giaban>0?[{buy:s.giamua/100,sell:s.giaban/100,area:a.chinhanh,time:a.updateDate}]:[]}),
job('fx',async()=>{const a=await get('https://www.vietcombank.com.vn/api/exchangerates?date='+date),x=a.Data.find(x=>x.currencyCode==='USD');return +x?.transfer>0&&+x.sell>0?[{buy:+x.transfer,sell:+x.sell,time:a.UpdatedDate}]:[]}),
job('events',async()=>{const a=await get('https://nfs.faireconomy.media/ff_calendar_thisweek.json');return a.filter(x=>x.country==='USD'||(['JPY','CNY','EUR'].includes(x.country)&&x.impact==='High')).filter(x=>new Date(x.date)>now).slice(0,8)})])
// Preserve the most recent complete SSI snapshot when an upstream source is unavailable.
if(fs.existsSync('vn30.json')){
 const saved=JSON.parse(fs.readFileSync('vn30.json','utf8'))
 if(saved?.at&&(!out.stocks||out.stocks.at<saved.at))out.stocks=saved
 if(out.stocks&&!out.stocks.data.some(x=>x.peDate)){
  try{out.stocks.data=await enrichVN(out.stocks.data)}catch(e){console.warn('VN30 ratios',e.message)}
 }
}
if(!['indices','stocks','coins','world'].some(k=>out[k]?.at===out.at))throw Error('No fresh prices')
fs.writeFileSync('market.json',JSON.stringify(out))
console.log(Object.entries(out).map(([k,v])=>[k,v.data?.length]))
