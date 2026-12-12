from pathlib import Path
from playwright.sync_api import sync_playwright
import re
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html='<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(p/'index.html').read_text())
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':1000});errors=[];loaded=set();page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  name=r.request.url.split('?')[0].split('/')[-1]
  if name in ['q6-top.png','q6-front.png']:loaded.add(name);r.fulfill(path=str(p/'images'/name),content_type='image/png')
  else:r.abort()
 page.route('**/*',route);page.set_content(html)
 for name in ['site.css','cockpit.css','smart.css']:page.add_style_tag(content=(p/name).read_text())
 page.evaluate('''()=>{window.calls=[];window.fetch=async(url)=>{calls.push(url);return {ok:true,json:async()=>({csrf:'test',status:{mode:'live',controlsEnabled:false,vehicleConfigured:true,busy:false,recoveryRequired:false,observation:{battery:50,batteryAt:new Date().toISOString(),state:'off'},camper:{phase:'idle',active:false,cycles:0}},auth:{hasTokens:true,blocked:false},snapshot:{savedAt:new Date().toISOString(),complete:true,fields:[]}})}};window.setInterval=()=>0;}''')
 page.add_script_tag(content=(p/'app.js').read_text());page.wait_for_function("document.querySelector('#auth').textContent==='歡迎回來'")
 page.evaluate('''()=>{document.documentElement.dataset.theme='rssport';document.querySelector('#vehicle').hidden=true;document.querySelector('#guard').hidden=false;window.setSample=()=>{const t=new Date(Date.now()-1000).toISOString();const f=(id,label,display)=>({id,group:'access',label,display,quality:'ok',capturedAt:t});const fs=[f('door_lock','中央門鎖','已上鎖'),f('doors','引擎蓋 門蓋狀態','已關閉'),f('doors','尾門 門蓋狀態','已關閉'),f('windows','天窗 車窗狀態','已關閉'),f('lights','左側 停車燈狀態','運作中'),f('lights','右側 停車燈狀態','已關閉')];for(const side of ['左前','右前','左後','右後']){fs.push(f('doors',side+' 門蓋狀態',side==='左前'?'未關閉':'已關閉'),f('windows',side+' 車窗狀態','已關閉'));}snapshot={savedAt:t,complete:true,fields:fs};lastSnapshotKey='';renderFields();};setSample();}''')
 page.wait_for_function("document.querySelector('#guard .q6-photo-top')!==null")
 assert page.locator('#guard .q6-photo-top [data-part]').count()==11
 assert page.locator('#guard [data-part=frontLeftDoor]').get_attribute('class')=='access-part state-open'
 assert page.locator('.q6-photo-top').count()==1
 assert page.locator('#guard .q6-photo-front').count()==1
 assert page.locator('#guard .q6-lamp[data-side=left]').get_attribute('data-state')=='warn'
 page.wait_for_timeout(300);assert loaded=={'q6-top.png','q6-front.png'},loaded

 for width in [1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
   box=page.locator('#guard .q6-photo-top').bounding_box();assert box['width']>0 and box['x']>=0 and box['x']+box['width']<=width
 assert not errors,errors
 assert page.evaluate("calls.every(c=>c==='/api/status')"),page.evaluate('calls')
 print('PASS: shared top view, 11 overlays, same guard state, left/right lamps, both local assets, 20 responsive checks; no new API calls or JS errors');b.close()
