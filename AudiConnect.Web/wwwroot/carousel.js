"use strict";
(() => {
 const byId = id => document.getElementById(id);
 const gallery = byId('vehicleGallery'); if (!gallery) return;
 const photo = byId('galleryPhoto'), fallback = byId('galleryFallback'), prev = byId('galleryPrev'), next = byId('galleryNext'), pause = byId('galleryPause'), dots = byId('galleryDots');
 const slots = ['01','02','03'].map(n => [
   `images/${n}.jpg`, `images/${n}.webp`, `images/q6-${n}.jpg`, `images/q6-${n}.webp`, `images/${n}.png`, `images/q6-${n}.png`
 ]);
 const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
 let slides = [], index = 0, timer = null, paused = reduced.matches, hover = false, focused = false;
 const stop = () => { if (timer !== null) clearInterval(timer); timer = null; };
 function schedule(){stop();if(slides.length>1&&!paused&&!hover&&!focused&&!document.hidden)timer=setInterval(()=>show(index+1),4000);}
 function show(n){if(!slides.length)return;index=(n+slides.length)%slides.length;photo.src=slides[index];photo.alt='Audi Q6 e-tron 車款照片 '+(index+1)+' / '+slides.length;photo.hidden=false;fallback.hidden=true;Array.from(dots.children).forEach((d,i)=>d.setAttribute('aria-current',String(i===index)));}
 function move(n){show(n);schedule();}
 prev.onclick=()=>move(index-1);next.onclick=()=>move(index+1);pause.onclick=()=>{paused=!paused;pause.textContent=paused?'播放':'暫停';schedule();};
 gallery.addEventListener('mouseenter',()=>{hover=true;schedule();});gallery.addEventListener('mouseleave',()=>{hover=false;schedule();});gallery.addEventListener('focusin',()=>{focused=true;schedule();});gallery.addEventListener('focusout',e=>{if(!gallery.contains(e.relatedTarget)){focused=false;schedule();}});
 gallery.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();move(index+(e.key==='ArrowRight'?1:-1));}});document.addEventListener('visibilitychange',schedule);
 function probe(src){return new Promise(resolve=>{const img=new Image();img.onload=()=>resolve(src);img.onerror=()=>resolve(null);img.src=src;});}
 async function firstAvailable(paths){for(const path of paths){const found=await probe(path);if(found)return found;}return null;}
 Promise.all(slots.map(firstAvailable)).then(results=>{slides=results.filter(Boolean);if(!slides.length)return;const multi=slides.length>1;prev.hidden=next.hidden=pause.hidden=!multi;pause.textContent=paused?'播放':'暫停';if(multi)slides.forEach((_,i)=>{const dot=document.createElement('button');dot.type='button';dot.className='gallery-dot';dot.setAttribute('aria-label','顯示第 '+(i+1)+' 張照片');dot.onclick=()=>move(i);dots.append(dot);});show(0);schedule();});
})();
