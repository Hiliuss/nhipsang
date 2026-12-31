// iOS installation is handled by the Safari share sheet.
(() => {
 const button = document.getElementById('install22')
 const guide = document.getElementById('ios22')
 const standalone = matchMedia('(display-mode: standalone)')
 const appleMobile = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
   (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
 function checkMode() {
   const installed = standalone.matches || navigator.standalone === true
   document.documentElement.classList.toggle('standalone22', installed)
   button.hidden = !appleMobile || installed
   if (button.hidden && guide.open) guide.close()
 }
 checkMode()
 standalone.addEventListener('change', checkMode)
 button.addEventListener('click', () => guide.showModal())
 guide.addEventListener('click', event => {
   if (event.target !== guide) return
   const r = guide.getBoundingClientRect()
   if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) guide.close()
 })
 const theme = document.querySelector('meta[name="theme-color"]')
 function syncColor() {
   theme.content = document.documentElement.dataset.night === 'true' ? '#111214' : '#f6f4ed'
 }
 syncColor()
 new MutationObserver(syncColor).observe(document.documentElement, {attributes:true, attributeFilter:['data-night']})
 if ('serviceWorker' in navigator && window.isSecureContext) {
   navigator.serviceWorker.register('./sw.js', {scope:'./',updateViaCache:'none'}).catch(() => {
     console.warn('Nhịp Sáng chưa thể bật màn hình ngoại tuyến.')
   })
 }
})()