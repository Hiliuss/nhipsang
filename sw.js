// Public launch fallback only. Never store requests, credentials or API responses.
const home = new URL(self.registration.scope)
const offline = `<!doctype html><html lang="vi"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Luma · Ngoại tuyến</title>
<style>
:root{color-scheme:light dark;--paper:#f6f6fc;--ink:#1c1c19}
@media(prefers-color-scheme:dark){:root{--paper:#10101a;--ink:#fffaf1}}
body{background:var(--paper);color:var(--ink);margin:0;font:17px/1.5 -apple-system,BlinkMacSystemFont,sans-serif;display:grid;place-items:center;min-height:100svh}
main{text-align:center;padding:28px;max-width:320px}
svg{height:60px;display:block;margin:0 auto 16px}
h1{font-size:30px;letter-spacing:-.04em;margin:18px auto 8px}
p{margin:0 auto 24px}
button{font:inherit;padding:12px 28px;background:var(--ink);color:var(--paper);border:none;border-radius:15px;font-weight:650}
</style></head>
<body><main><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
<defs><linearGradient id="bg" x2=".85" y2="1"><stop stop-color="#9674ff"/><stop offset=".52" stop-color="#7553ed"/><stop offset="1" stop-color="#4325bc"/></linearGradient><linearGradient id="tail" x2=".7" y2=".4"><stop stop-color="#c5a2ff"/><stop offset="1" stop-color="#fff"/></linearGradient></defs>
<rect width="100" height="100" rx="28" fill="url(#bg)"/>
<path d="M29 30Q30 18 42 18h11L42 61l-19 6Z" fill="white"/>
<path d="M23 67Q23 60 35 59l42-7-2 11q-1 9-10 11l-30 5q-13 1-12-12Z" fill="url(#tail)"/>
<path d="M72 17Q73 30 87 33Q73 34 70 49Q68 35 55 33Q69 31 72 17Z" fill="#ffdb75"/>
</svg><b>Luma</b>
<h1>Chưa có kết nối</h1>
<p>Hãy kết nối Wi-Fi hoặc dữ liệu di động để mở bản tin cá nhân.</p>
<button type="button" onclick="location.reload()">Thử lại</button></main>
<script>window.addEventListener('online',()=>location.reload(),{once:true})</script>
</body></html>`
self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()))
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()))
self.addEventListener('fetch',event=>{
 const request = event.request
 if (request.mode !== 'navigate' || request.method !== 'GET' || request.headers.has('Authorization')) return
 const url = new URL(request.url)
 if (url.origin !== home.origin || ![home.pathname, home.pathname+'index.html'].includes(url.pathname)) return
 event.respondWith(fetch(request, {cache:'no-cache'}).catch(()=>new Response(offline,{
   status:503,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}
 })))
})
