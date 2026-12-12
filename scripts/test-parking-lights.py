from pathlib import Path
from playwright.sync_api import sync_playwright
import re
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html='<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(p/'index.html').read_text())
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
 page=b.new_page(viewport={'width':1204,'height':904}); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  if r.request.url.split('?')[0] in ['https://local.test/images/q6-front.png','https://local.test/images/q6-top.png']:r.fulfill(path=str(p/'images'/r.request.url.split('?')[0].split('/')[-1]),content_type='image/png')
  else:r.abort()
 page.route('**/*',route);page.set_content(html);page.add_style_tag(content=(p/'site.css').read_text())
 page.evaluate('''()=>{window.fetch=async()=>({ok:true,json:async()=>({csrf:'test',status:{mode:'live',controlsEnabled:false,vehicleConfigured:true,busy:false,recoveryRequired:false,observation:{battery:50,batteryAt:new Date().toISOString(),state:'off'},camper:{phase:'idle',active:false,cycles:0}},auth:{hasTokens:true,blocked:false},snapshot:{savedAt:new Date().toISOString(),complete:true,fields:[]}})});window.setInterval=()=>0;}''')
 page.add_script_tag(content=(p/'app.js').read_text());page.wait_for_function("document.querySelector('#auth').textContent==='歡迎回來'")
 page.evaluate('''()=>{document.querySelector('#vehicle').hidden=true;document.querySelector('#guard').hidden=false;window.sample=(side,display,age=0,quality='ok')=>({id:'lights',label:(side==='left'?'左側':'右側')+' 停車燈狀態',display,quality,capturedAt:new Date(Date.now()-age).toISOString()});window.setLights=(left,right)=>{const f=[left,right].flat().filter(Boolean);snapshot={savedAt:new Date().toISOString(),complete:true,fields:f.length?f:[{id:'door_lock',group:'access',label:'車門鎖',display:'已上鎖',quality:'ok',capturedAt:new Date().toISOString()}]};for(const item of snapshot.fields)item.group='access';lastSnapshotKey='';renderFields();};}''')
 def state(side):return page.locator(f'.q6-lamp[data-side="{side}"]').get_attribute('data-state')
 def opacity(side):return page.locator(f'.q6-lamp[data-side="{side}"]').evaluate('(e)=>getComputedStyle(e.querySelector(".q6-lamp-glow")).opacity')
 cases=[("sample('left','運作中'),sample('right','已關閉')",'warn','ok'),("sample('left','已關閉'),sample('right','運作中')",'ok','warn'),("sample('left','已關閉'),sample('right','已關閉')",'ok','ok'),("sample('left','運作中'),sample('right','運作中')",'warn','warn'),("sample('left','運作中',1900000),null",'unknown','unknown'),("sample('left','運作中',-60000),sample('right','未關閉')",'unknown','unknown'),("sample('left','運作中',0,'unrecognized'),null",'unknown','unknown'),("[{...sample('left','運作中'),capturedAt:'2026-12-01T00:00:00Z'},{...sample('left','已關閉'),capturedAt:'2026-12-01T00:00:00Z'}],null",'unknown','unknown')]
 for js,l,r in cases:
  page.evaluate('setLights('+js+')');assert (state('left'),state('right'))==(l,r);page.wait_for_timeout(260);assert float(opacity('left'))==(.8 if l=='warn' else 0);assert float(opacity('right'))==(.8 if r=='warn' else 0)
 page.evaluate("setLights(sample('left','運作中'),sample('right','已關閉'))");page.wait_for_function("document.querySelector('.q6-light-illustration').viewBox.baseVal.width===560")
 for width in [1204,768,390,320]:
  page.set_viewport_size({'width':width,'height':904})
  for theme in ['white','dark','racing']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   svg=page.locator('.q6-light-illustration').bounding_box(); assert abs(svg['width']/svg['height']-560/420)<.01; assert svg['x']>=0 and svg['x']+svg['width']<=width; assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
 page.set_viewport_size({'width':1204,'height':904});page.evaluate("document.documentElement.dataset.theme='racing';setLights(sample('left','運作中'),sample('right','運作中'))");page.wait_for_function("document.querySelector('.q6-light-illustration').viewBox.baseVal.width===560");page.wait_for_timeout(300)
 assert not errors,errors
 print('PASS: 8 light state combinations, 12 responsive diagram checks; no browser JS errors');b.close()
