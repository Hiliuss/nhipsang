// Public launch fallback only. Never store requests, credentials or API responses.
const home = new URL(self.registration.scope)
const offline = `<!doctype html><html lang="vi"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Nhịp Sáng · Ngoại tuyến</title>
<style>
:root{color-scheme:light dark;--paper:#f6f4ed;--ink:#1c1c19}
@media(prefers-color-scheme:dark){:root{--paper:#111214;--ink:#fffaf1}}
body{background:var(--paper);color:var(--ink);margin:0;font:17px/1.5 -apple-system,BlinkMacSystemFont,sans-serif;display:grid;place-items:center;min-height:100svh}
main{text-align:center;padding:28px;max-width:320px}
svg{height:60px;display:block;margin:0 auto 16px}
h1{font-size:30px;letter-spacing:-.04em;margin:18px auto 8px}
p{margin:0 auto 24px}
button{font:inherit;padding:12px 28px;background:var(--ink);color:var(--paper);border:none;border-radius:15px;font-weight:650}
</style></head>
<body><main><svg xmlns="http://www.w3.org/2000/svg" viewBox="-25 -25 50 50"><g fill="none" stroke="#fa571b" stroke-width="4.3"><path transform="rotate(0)" d="M0-24L5-9"/><path transform="rotate(22.5)" d="M0-24L5-9"/><path transform="rotate(45)" d="M0-24L5-9"/><path transform="rotate(67.5)" d="M0-24L5-9"/><path transform="rotate(90)" d="M0-24L5-9"/><path transform="rotate(112.5)" d="M0-24L5-9"/><path transform="rotate(135)" d="M0-24L5-9"/><path transform="rotate(157.5)" d="M0-24L5-9"/><path transform="rotate(180)" d="M0-24L5-9"/><path transform="rotate(202.5)" d="M0-24L5-9"/><path transform="rotate(225)" d="M0-24L5-9"/><path transform="rotate(247.5)" d="M0-24L5-9"/><path transform="rotate(270)" d="M0-24L5-9"/><path transform="rotate(292.5)" d="M0-24L5-9"/><path transform="rotate(315)" d="M0-24L5-9"/><path transform="rotate(337.5)" d="M0-24L5-9"/></g></svg><b>Nhịp Sáng</b>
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