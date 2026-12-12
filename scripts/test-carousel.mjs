import fs from 'node:fs';import vm from 'node:vm';import assert from 'node:assert/strict';
const code=fs.readFileSync(new URL('../AudiConnect.Web/wwwroot/carousel.js',import.meta.url),'utf8');
async function run(available,reduced=false){
 const ids=['vehicleGallery','galleryPhoto','galleryFallback','galleryPrev','galleryNext','galleryPause','galleryDots'];
 function elem(){return {hidden:true,children:[],attrs:{},listeners:{},append(x){this.children.push(x)},setAttribute(k,v){this.attrs[k]=v},addEventListener(k,v){this.listeners[k]=v},contains(){return false}}}
 const el=Object.fromEntries(ids.map(x=>[x,elem()]));el.galleryFallback.hidden=false;
 let ticks=new Map(),counter=0;const document={hidden:false,getElementById:id=>el[id],createElement:()=>elem(),addEventListener(){}};
 class Image{set src(v){queueMicrotask(()=>available.includes(v)?this.onload():this.onerror())}}
 vm.runInNewContext(code,{document,Image,window:{matchMedia:()=>({matches:reduced})},setInterval:(fn,ms)=>{assert.equal(ms,4000);ticks.set(++counter,fn);return counter},clearInterval:id=>ticks.delete(id)});
 await new Promise(resolve=>setImmediate(resolve));return {el,ticks};
}
let {el,ticks}=await run(['images/q6-01.jpg','images/q6-02.jpg','images/q6-03.jpg']);assert.equal(el.galleryPhoto.src,'images/q6-01.jpg');assert.equal(el.galleryFallback.hidden,true);assert.equal(el.galleryDots.children.length,3);assert.equal(ticks.size,1);[...ticks.values()][0]();assert.equal(el.galleryPhoto.src,'images/q6-02.jpg');el.galleryNext.onclick();assert.equal(el.galleryPhoto.src,'images/q6-03.jpg');el.galleryNext.onclick();assert.equal(el.galleryPhoto.src,'images/q6-01.jpg');el.galleryPrev.onclick();assert.equal(el.galleryPhoto.src,'images/q6-03.jpg');el.galleryDots.children[1].onclick();assert.equal(el.galleryPhoto.src,'images/q6-02.jpg');assert.equal(el.galleryDots.children[1].attrs['aria-current'],'true');el.galleryPause.onclick();assert.equal(ticks.size,0);el.galleryPause.onclick();assert.equal(ticks.size,1);el.vehicleGallery.listeners.mouseenter();assert.equal(ticks.size,0);el.vehicleGallery.listeners.mouseleave();assert.equal(ticks.size,1);console.log('PASS: auto rotation, manual controls, wrap, pause and hover');
({el,ticks}=await run(['images/q6-02.jpg']));assert.equal(el.galleryPhoto.src,'images/q6-02.jpg');assert.equal(el.galleryNext.hidden,true);assert.equal(ticks.size,0);console.log('PASS: missing photos skipped; one photo does not rotate');
({el,ticks}=await run([]));assert.equal(el.galleryFallback.hidden,false);assert.equal(el.galleryPhoto.hidden,true);assert.equal(ticks.size,0);console.log('PASS: all missing shows placeholder');
({el,ticks}=await run(['images/q6-01.jpg','images/q6-02.jpg'],true));assert.equal(ticks.size,0);assert.equal(el.galleryPause.textContent,'播放');console.log('PASS: reduced motion initially paused');
