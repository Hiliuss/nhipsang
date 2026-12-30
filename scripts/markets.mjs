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
async function indices(){
 const rows=(await get('https://api-finfo.vndirect.com.vn/v4/vnmarket_prices?sort=date:desc&q=code:VNINDEX,VN30,HNX&size=65')).data
 return ['VNINDEX','VN30','HNX'].flatMap(code=>{
 const series=rows.filter(x=>x.code===code&&x.close>0)
 if(!series.length)return []
 const {date,time,close,change,pctChange,advances,noChange,declines,nmValue}=series[0]
 return [{code,date,time,close,change,pctChange,advances,noChange,declines,nmValue,line:series.slice(0,20).reverse().map(x=>x.close)}]
 })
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
 id:x.id,code:x.symbol.toUpperCase(),rank:x.market_cap_rank,price:x.current_price,day:x.price_change_percentage_24h_in_currency,week:x.price_change_percentage_7d_in_currency,vol:x.total_volume,at:x.last_updated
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
 rows.push({id,name,line,price:line.at(-1),p:(line.at(-1)/line.at(-2)-1)*100,at:new Date(r.meta.regularMarketTime*1000).toISOString()})
 }
 return rows
}
await Promise.all([job('indices',indices),job('stocks',stocks),job('coins',coins),job('world',world),
job('gold',async()=>{const a=await get('https://edge-api.pnj.io/ecom-frontend/v1/get-gold-price'),s=a.data.find(x=>x.masp==='SJC');return s?.giamua>0&&s.giaban>0?[{buy:s.giamua/100,sell:s.giaban/100,area:a.chinhanh,time:a.updateDate}]:[]}),
job('fx',async()=>{const a=await get('https://www.vietcombank.com.vn/api/exchangerates?date='+date),x=a.Data.find(x=>x.currencyCode==='USD');return +x?.transfer>0&&+x.sell>0?[{buy:+x.transfer,sell:+x.sell,time:a.UpdatedDate}]:[]}),
job('events',async()=>{const a=await get('https://nfs.faireconomy.media/ff_calendar_thisweek.json');return a.filter(x=>x.country==='USD'||(['JPY','CNY','EUR'].includes(x.country)&&x.impact==='High')).filter(x=>new Date(x.date)>now).slice(0,8)})])
if(!['indices','stocks','coins','world'].some(k=>out[k]?.at===out.at))throw Error('No fresh prices')
fs.writeFileSync('market.json',JSON.stringify(out))
console.log(Object.entries(out).map(([k,v])=>[k,v.data?.length]))
