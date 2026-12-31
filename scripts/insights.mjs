import fs from 'node:fs'
const file='insights.json', market=JSON.parse(fs.readFileSync('market.json')), old=fs.existsSync(file)?JSON.parse(fs.readFileSync(file)):{}
const now=new Date(),at=now.toISOString(),day=at.slice(0,10)
const rows=k=>market[k]?.data||[], coins=rows('coins'),stocks=rows('stocks')
const out={at,crypto:{},vn:{},us:{}}
const num=n=>n!=null&&Number.isFinite(+n)?+n:null
async function get(url){
 try{
 const r=await fetch(url,{signal:AbortSignal.timeout(12000)})
 if(!r.ok)throw Error(r.status)
 return await r.json()
 }catch(e){console.log(new URL(url).hostname,e.message)}
}
const id=x=>out.crypto[x.id]??={}
async function activity(){
 const base='https://community-api.coinmetrics.io/v4/'
 const catalog=(await get(base+'catalog-v2/asset-metrics?metrics=AdrActCnt,TxCnt&page_size=10000'))?.data||[]
 const map={bitcoin:'btc',ethereum:'eth',dogecoin:'doge',litecoin:'ltc',zcash:'zec',monero:'xmr',ripple:'xrp',stellar:'xlm',tron:'trx','bitcoin-cash':'bch',cardano:'ada',polkadot:'dot',algorand:'algo','ethereum-classic':'etc','internet-computer':'icp','avalanche-2':'avaxc',tether:'usdt_eth','usd-coin':'usdc_eth','shiba-inu':'shib_eth',chainlink:'link',uniswap:'uni',aave:'aave',dai:'dai','ethena-usde':'usde_eth','paypal-usd':'pyusd_eth','tether-gold':'xaut','pax-gold':'paxg',quant:'qnt',true_usd:'tusd_eth',euro_coin:'eurc_eth','leo-token':'leo_eth',usdd:'usdd_eth',binancecoin:'bnb'}
 const start=new Date(+now-17*864e5).toISOString().slice(0,10)
 for(const metric of ['AdrActCnt','TxCnt']){
 const codes=coins.map(x=>map[x.id]).filter(c=>catalog.some(t=>t.asset===c&&t.metrics.some(m=>m.metric===metric&&m.frequencies.some(f=>f.frequency==='1d'&&f.community&&f.max_time>=start))))
 if(!codes.length)continue
 const url=base+'timeseries/asset-metrics?assets='+codes.join(',')+'&metrics='+metric+'&frequency=1d&start_time='+start+'&page_size=1000'
 const data=(await get(url))?.data||[]
 for(const x of coins){
 const key=map[x.id]
 const s=data.filter(t=>t.asset===key&&t.time.slice(0,10)<day&&num(t[metric])!=null).sort((a,b)=>a.time.localeCompare(b.time)).slice(-14)
 if(s.length!==14||Date.parse(s[13].time)-Date.parse(s[0].time)!==13*864e5)continue
 id(x)[metric]={key,end:s[13].time.slice(0,10),line:s.map(t=>+t[metric])}
 }
 }
}
async function pools(){
 const all=await get('https://api.coingecko.com/api/v3/coins/list?include_platform=true')
 if(!all)return
 for(const x of coins){
 const t=all.find(y=>y.id===x.id&&y.symbol.toUpperCase()===x.code)
 if(t)id(x).addresses=Object.entries(t.platforms||{}).filter(([k,v])=>k&&v&&v.length<150).slice(0,3)
 }
 const nets={ethereum:'eth',solana:'solana','binance-smart-chain':'bsc',base:'base','arbitrum-one':'arbitrum','polygon-pos':'polygon-pos','avalanche':'avax','optimistic-ethereum':'optimism'}
 for(const [chain,network] of Object.entries(nets)){
 const entries=coins.map(x=>[x,all.find(y=>y.id===x.id&&y.symbol.toUpperCase()===x.code)?.platforms?.[chain]]).filter(([x,a])=>!id(x).pool&&a&&/^[a-zA-Z0-9]{25,70}$/.test(a))
 while(entries.length){
 const part=entries.splice(0,25),base='https://api.geckoterminal.com/api/v2/networks/'+network
 const data=await get(base+'/tokens/multi/'+part.map(t=>t[1]).join(',')+'?include=top_pools')
 const normalize=s=>network==='solana'?s:s?.toLowerCase()
 for(const [x,address] of part){
 const token=data?.data?.find(t=>normalize(t.attributes.address)===normalize(address))
 if(!token)continue
 const links=token.relationships?.top_pools?.data||[]
 const p=data.included?.filter(t=>links.some(k=>k.id===t.id)&&t.attributes.reserve_in_usd>0&&[t.relationships?.base_token?.data?.id,t.relationships?.quote_token?.data?.id].includes(token.id)).sort((a,b)=>b.attributes.reserve_in_usd-a.attributes.reserve_in_usd)[0]
 if(!p)continue
 const a=p.attributes,h=a.transactions?.h24||{}
 id(x).pool={address,network,pair:a.name,contract:a.address,dex:p.relationships.dex?.data?.id,reserve:num(a.reserve_in_usd),volume:num(a.volume_usd?.h24),count:h.buys!=null&&h.sells!=null?h.buys+h.sells:null,traders:h.unique_traders}
 }
 await new Promise(r=>setTimeout(r,6800))
 }
 }
}
async function chains(){
 const queue=coins.filter(x=>x.name&&x.tvl>0)
 await Promise.all(Array.from({length:2},async()=>{
 while(queue.length){
 const x=queue.shift()
 for(const endpoint of ['dexs','fees']){
 const a=await get('https://api.llama.fi/overview/'+endpoint+'/'+encodeURIComponent(x.name)+'?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true')
 if(a?.total24h>0)id(x)[endpoint]={day:a.total24h,week:a.total7d,prev:a.total14dto7d,change:a.change_1d}
 }
 }
 }))
}
async function stable(){
 const tokens=(await get('https://stablecoins.llama.fi/stablecoins?includePrices=true'))?.peggedAssets||[]
 for(const x of coins.filter(x=>x.supply)){
 const t=tokens.find(t=>t.gecko_id===x.id&&t.symbol.toUpperCase()===x.code)
 if(!t)continue
 const amount=t.circulating?.[t.pegType]
 const top=Object.entries(t.chainCirculating||{}).map(([name,d])=>[name,d.current?.[t.pegType]]).filter(([n,v])=>v>0).sort((a,b)=>b[1]-a[1])
 if(top.length&&amount>0&&top[0][1]<=amount)id(x).distribution={largest:top[0][0],pct:top[0][1]/amount*100,peg:t.pegType}
 }
}
async function prices(){
 const a=await get('https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=100&page=1&sparkline=true&price_change_percentage=24h,7d')
 if(!Array.isArray(a))return
 for(const x of coins){
 const t=a.find(z=>z.id===x.id)
 if(!t)continue
 const line=t.sparkline_in_7d?.price?.filter((v,i)=>i%4===0&&v>0).map(v=>+v.toPrecision(6))
 id(x).quote={line,cap:t.market_cap,fdv:t.fully_diluted_valuation,high:t.high_24h,low:t.low_24h,at:t.last_updated,label:t.name,icon:t.image}
 }
}
async function vn(){
 const data=(await get('https://api-finfo.vndirect.com.vn/v4/ratios?q=code:'+stocks.map(x=>x.code).join(',')+'~itemCode:51001,51002,51003,51007,51033,51006,51012&sort=reportDate:desc&size=500'))?.data||[]
 for(const x of stocks){
 const list=data.filter(t=>t.code===x.code&&t.reportDate<=x.date)
 const row={}
 for(const [k,c] of Object.entries({max:51001,min:51002,cap:51003,beta:51007,yield:51033,pe:51006,pb:51012})){
 const a=list.find(t=>+t.itemCode===c)
 if(a)row[k]={v:a.value,d:a.reportDate}
 }
 if(Object.keys(row).length)out.vn[x.code]=row
 }
}
async function sec(){
 for(const x of rows('us').filter(x=>x.cik)){
 const json=await get('https://data.sec.gov/api/xbrl/companyfacts/CIK'+String(x.cik).padStart(10,'0')+'.json')
 const facts=json?.facts?.['us-gaap']
 if(!facts)continue
 const net=(facts.NetIncomeLoss?.units.USD||[]).filter(t=>t.start&&t.end&&t.filed<=day&&['10-Q','10-K'].includes(t.form))
 const period=t=>(Date.parse(t.end)-Date.parse(t.start))/864e5
 const list=net.filter(t=>period(t)>79&&period(t)<100||period(t)>350&&period(t)<380).sort((a,b)=>b.end.localeCompare(a.end)||b.filed.localeCompare(a.filed))
 const f=list[0];if(!f)continue
 const row={start:f.start,end:f.end,net:f.val,acc:f.accn,filed:f.filed,form:f.form}
 const prev=list.find(t=>Math.abs((Date.parse(f.end)-Date.parse(t.end))/864e5-365)<10&&Math.abs(period(f)-period(t))<12)
 if(prev)row.previous=prev.val
 for(const [k,props] of Object.entries({rev:['RevenueFromContractWithCustomerExcludingAssessedTax','Revenues','SalesRevenueNet'],op:['OperatingIncomeLoss'],cash:['NetCashProvidedByUsedInOperatingActivities'],invest:['PaymentsToAcquirePropertyPlantAndEquipment']})){
 for(const code of props){
 const all=facts[code]?.units.USD||[],v=all.find(t=>t.accn===f.accn&&t.start===f.start&&t.end===f.end)
 if(!v)continue
 row[k]=v.val
 if(prev&&k==='rev')row.revPrev=all.find(t=>t.start===prev.start&&t.end===prev.end)?.val
 break
 }
 }
 out.us[x.code]=row
 await new Promise(r=>setTimeout(r,300))
 }
}
// Match exchange contracts by reviewed asset IDs, never by the ticker alone.
const contracts={bitcoin:'BTC',ethereum:'ETH',solana:'SOL',ripple:'XRP',dogecoin:'DOGE',cardano:'ADA',chainlink:'LINK',sui:'SUI',avalanche2:'AVAX',hyperliquid:'HYPE',litecoin:'LTC',binancecoin:'BNB',polkadot:'DOT',tron:'TRX',uniswap:'UNI',near:'NEAR',aave:'AAVE',stellar:'XLM',zcash:'ZEC',bittensor:'TAO','bitcoin-cash':'BCH',monero:'XMR',aptos:'APT',arbitrum:'ARB',optimism:'OP',filecoin:'FIL',cosmos:'ATOM',hedera:'HBAR',toncoin:'TON',ondo:'ONDO'}
async function perpetuals(){
 const r=await fetch('https://api.hyperliquid.xyz/info',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({type:'metaAndAssetCtxs'}),signal:AbortSignal.timeout(10000)})
 if(!r.ok)throw Error('Hyperliquid '+r.status)
 const [{universe},ctx]=await r.json()
 if(universe.length!==ctx.length)return
 for(const x of coins){
 if(contracts[x.id]!==x.code)continue
 const c=ctx[universe.findIndex(t=>!t.isDelisted&&t.name===x.code)]
 if(!(c?.markPx>0&&c.openInterest>0&&c.dayNtlVlm>0)||num(c.funding)==null)continue
 id(x).perp={at,oi:+c.openInterest*c.markPx,volume:+c.dayNtlVlm,funding:+c.funding*100,mark:+c.markPx}
 }
}
async function cmc(){
 const base='https://pro-api.coinmarketcap.com/public-api/v3/cryptocurrency/listings/latest?start=1&convert=USD&limit='
 for(const size of [100,10]){
 const list=(await get(base+size))?.data
 if(!list)break
 if(!Array.isArray(list)||!list.length)continue
 
 for(const x of coins){
 const t=list.find(t=>t.symbol===x.code&&(t.slug===x.id||contracts[x.id]===x.code||['USDT','USDC'].includes(x.code)))
 const q=t?.quote?.USD||t?.quote?.[0]||t?.quotes?.find?.(z=>z.name==='USD')||t?.quote||t
 if(!(q?.price>0)||!/^[-a-z0-9]+$/.test(t.slug)||Math.abs(q.price/x.price-1)>.35)continue
 id(x).cmc={at:q.last_updated||t.last_updated||at,price:+q.price,slug:t.slug,rank:num(t.cmc_rank),cap:num(q.market_cap),volume:num(q.volume_24h)}
 }
 if(coins.some(x=>out.crypto[x.id]?.cmc))break
 }
}

// Candidate filings are starting points for review, never proof of buying.
async function disclosures(){
 const names={bitcoin:[['Strategy',1050446]],ethereum:[['BitMine',1829311]],solana:[['Forward Industries',38264]]}
 for(const [key,issuers] of Object.entries(names)){
  const x=coins.find(t=>t.id===key)
  if(!x)continue
  const notices=[]
  for(const [issuer,cik] of issuers){
   const r=await get('https://data.sec.gov/submissions/CIK'+String(cik).padStart(10,'0')+'.json')
   if(!r?.name?.toLowerCase().includes(issuer.toLowerCase()))continue
   const f=r.filings?.recent
   if(!f)continue
   const i=f.form.findIndex((v,j)=>v==='8-K'&&Date.parse(f.filingDate[j])>+now-40*864e5)
   if(i<0||!/^[\w.-]+\.html?$/.test(f.primaryDocument[i])||!/^(\d{10}-\d\d-\d{6})$/.test(f.accessionNumber[i]))continue
   notices.push({date:f.filingDate[i],title:issuer+' · 8-K',url:'https://www.sec.gov/Archives/edgar/data/'+cik+'/'+f.accessionNumber[i].replaceAll('-','')+'/'+f.primaryDocument[i]})
  }
  if(notices.length)id(x).notices=notices
 }
}
async function vietnamFilings(){
 const response=await fetch('https://vietstock.vn/739/chung-khoan/giao-dich-noi-bo.rss',{signal:AbortSignal.timeout(10000)})
 if(!response.ok)return
 const xml=await response.text()
 const val=s=>s?.replace(/<!\[CDATA\[|\]\]>/g,'').replace(/<[^>]*>/g,'').replace(/&amp;/g,'&').trim()
 for(const [item] of xml.matchAll(/<item\b[^>]*>[\s\S]*?<\/item>/gi)){
  const title=val(item.match(/<title>(.*?)<\/title>/si)?.[1])
  const url=val(item.match(/<link>(.*?)<\/link>/si)?.[1])
  const t=Date.parse(val(item.match(/<pubDate>(.*?)<\/pubDate>/si)?.[1]))
  if(!title||!/^https:\/\/vietstock\.vn\//.test(url)||!(t<=+now&&+now-t<30*864e5))continue
  for(const x of stocks){
   if(!/^[A-Z0-9]{3}$/.test(x.code)||!title.split(/[^A-Z0-9]/).includes(x.code))continue
   const dest=out.vn[x.code]??={}
   ;(dest.notices??=[]).push({title:title.slice(0,175),url,date:new Date(t+7*3600e3).toISOString().slice(0,10)})
  }
 }
}

await Promise.allSettled([cmc(),perpetuals(),activity(),stable(),pools(),prices(),chains(),vn(),sec()]).then(a=>a.forEach(r=>{if(r.status==='rejected')console.log(r.reason.message)}))
for(const key of ['crypto','us','vn']){
 for(const [k,v] of Object.entries(out[key]))if(!Object.keys(v).length)delete out[key][k]
 for(const [k,v] of Object.entries(old[key]||{}))if(!out[key][k]&&Date.parse(at)-Date.parse(v.at||old.at)<7*864e5)out[key][k]={...v,at:v.at||old.at}
}
for(const [k,v] of Object.entries(out.crypto)){
 const was=old.crypto?.[k]
 for(const field of ['perp','cmc','pool','dexs','fees','TxCnt','AdrActCnt','distribution'])if(!v[field]&&was?.[field]&&Date.parse(at)-Date.parse(was[field].at||was.at||old.at)<36*3600000)v[field]={...was[field],at:was[field].at||was.at||old.at}
}
await Promise.allSettled([disclosures(),vietnamFilings()])
for(const k of ['vn','crypto'])for(const [code,v] of Object.entries(out[k])){
 const history=[...(v.notices||[]),...(old[k]?.[code]?.notices||[])]
 v.notices=history.filter((n,i)=>Date.parse(n.date)>+now-40*864e5&&history.findIndex(t=>t.url===n.url)===i).sort((a,b)=>b.date.localeCompare(a.date)).slice(0,3)
 if(!v.notices.length)delete v.notices
}
console.log('Coverage',Object.keys(out.vn).length,Object.keys(out.us).length,...['cmc','perp','pool','TxCnt','AdrActCnt','quote','dexs','fees'].map(k=>[k,Object.values(out.crypto).filter(x=>x[k]).length]))
fs.writeFileSync(file,JSON.stringify(out))