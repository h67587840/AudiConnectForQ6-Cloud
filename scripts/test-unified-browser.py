from pathlib import Path
from playwright.sync_api import sync_playwright
import re,base64
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html=re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(p/'index.html').read_text())
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html);page.add_style_tag(content=(p/'site.css').read_text());page.evaluate('''()=>{window.calls=[];window.ready=true;window.enabled=false;window.busy=false;window.climate='off';window.posts=[];window.accept=true;window.confirm=()=>accept;const now=new Date().toISOString();const f=(id,group,display,label=id,number=null)=>({id,group,display,label,number,quality:'ok',capturedAt:now});window.fetch=async(url,opts)=>{calls.push(url);if(opts?.method==='POST'){const body=JSON.parse(opts.body);posts.push({url,body,csrf:opts.headers['X-CSRF-Token']});if(url.endsWith('/start'))climate='on';if(url.endsWith('/stop'))climate='off';return {ok:true,json:async()=>({id:body.requestId,state:'running'})};}if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>({id:url.split('/').pop(),state:'succeeded'})};if(url.startsWith('/api/charges?'))return {ok:true,json:async()=>({records:[{at:'2026-12-01T00:00:00Z',state:'charging',powerKw:7,soc:55,type:'AC'},{at:'2026-12-01T00:30:00Z',state:'charging',powerKw:7,soc:60,type:'AC'}],truncated:false})};return {ok:true,json:async()=>({csrf:'test',status:{mode:'live',controlsEnabled:enabled,vehicleConfigured:true,busy:busy,recoveryRequired:false,observation:{battery:60,batteryAt:now,state:climate,capturedAt:now},camper:{phase:'idle',active:false,cycles:0}},auth:{hasTokens:ready,blocked:false},snapshot:{savedAt:now,complete:false,fields:[f('health_warnings','health','空回報（無法確認健康狀態）'),f('capability_count','health','67'),f('capability_0','capabilities','允許停用 · 狀態：未知','climatisation'),f('capability_expiry_0','capability_expiry','2028-01-01'),f('climate_mode','climate','舒適'),f('charging','energy','充電中'),f('plug','energy','已連接'),f('charge_led','energy','綠色'),f('charge_scenario','energy','immediate'),f('battery','energy','60 %','電池電量',60)]}})}};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}})}''')
 for s in ['theme.js','app.js','tabs.js','insights.js']:page.add_script_tag(content=(p/s).read_text())
 page.wait_for_function("document.querySelector('#auth').textContent==='歡迎回來'")
 page.locator('#tab-health').click();page.wait_for_function("document.querySelector('#capRows').textContent.includes('climatisation')");assert '67' in page.locator('#healthCards').inner_text();assert '期限未過' in page.locator('#capRows').inner_text()
 page.locator('#tab-charges').click();page.wait_for_function("document.querySelector('#chargeStats').textContent.includes('3.5 kWh')");assert '8.05 元' in page.locator('#chargeStats').inner_text();assert page.locator('#chargePrice').input_value()=='2.3'
 page.locator('#tab-vehicle').click();assert page.locator('#quick-climate').is_disabled();assert page.locator('#quick-read').is_enabled();assert page.locator('#pendingControls button:enabled').count()==0;assert 'climatisation' in page.locator('#controlClimate').inner_text();assert page.locator('[role=tab]').count()==10;assert page.locator('#vehicleTitle').inner_text()=='智慧中心'
 page.locator('#tab-batterycenter').click();assert page.locator('.charge-port-led.led-green.led-active').count()==1
 for width in [1280,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  for theme in ['white','dark','racing']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   for panel in ['health','charges','vehicle']:
    page.locator('#tab-'+panel).click();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme,panel);assert page.locator('#quickRail').is_visible();assert page.locator('#quick-read').is_visible()==(width>720)
 page.set_viewport_size({'width':1280,'height':1100});page.evaluate("document.documentElement.dataset.theme='dark'");page.locator('#tab-charges').click();page.wait_for_function("document.querySelector('#chargeStats').textContent.includes('3.5 kWh')");pass
 page.locator('#tab-health').click();pass
 page.locator('#tab-vehicle').click();
 page.evaluate("enabled=true");page.evaluate('update()');page.wait_for_function("!document.querySelector('#quick-climate').disabled")
 photo=Path('/mnt/data/q6-01.webp')
 if photo.exists():
  data='data:image/webp;base64,'+base64.b64encode(photo.read_bytes()).decode();page.evaluate("src=>{const img=document.querySelector('#galleryPhoto');img.src=src;img.hidden=false;document.querySelector('#galleryFallback').hidden=true}",data)
 assert page.locator('#quickActions button').count()==10
 # Shortcut action on a different tab, confirmation cancellation, one POST per click.
 page.locator('#tab-guard').click();page.evaluate('accept=false');page.locator('#quick-climate').click();assert page.evaluate('posts.length')==0
 page.evaluate('accept=true');page.locator('#quick-climate').click();page.wait_for_function("posts.length===1 && posts[0].url==='/api/vehicle/start'");page.wait_for_function("document.querySelector('#quickFeedback').textContent.includes('操作完成')");assert page.locator('#tab-guard').get_attribute('aria-selected')=='true'
 for key in ['stop','refresh']:
  selector='#quick-climate' if key=='stop' else '#quick-refresh'
  if key=='stop':page.wait_for_function("document.querySelector('#quick-climate').dataset.action==='stop'")
  page.wait_for_function("!document.querySelector('"+selector+"').disabled");page.locator(selector).click();page.wait_for_function("posts.some(p=>p.url==='/api/vehicle/"+key+"')");page.wait_for_function("document.querySelector('#quickFeedback').textContent.includes('操作完成')")
 page.locator('#quick-read').click();page.wait_for_function("document.querySelector('#readProgress').open && document.querySelector('#readProgressState').textContent==='車況讀取完成'");page.locator('#readProgressDone').click();assert page.evaluate("posts.length===4 && new Set(posts.map(x=>x.url)).size===4 && posts.every(x=>x.csrf==='test' && x.body.requestId)")
 page.evaluate('busy=true');page.evaluate('update()');assert page.locator('#quick-climate').is_disabled();assert page.locator('#quick-read').is_disabled();assert page.locator('#quick-refresh').is_disabled()
 page.evaluate('busy=false;enabled=false');page.evaluate('update()');assert page.locator('#quick-climate').is_disabled();assert page.locator('#quick-read').is_enabled()
 page.set_viewport_size({'width':390,'height':844});assert not page.locator('#quick-read').is_visible();page.locator('#quickToggle').click();assert page.locator('#quick-read').is_visible();page.keyboard.press('Escape');assert not page.locator('#quick-read').is_visible()
 print('PASS: 4 unique POSTs, CSRF, confirmation cancellation, read dialog, cross-tab, mobile disclosure, busy and read-only gating')
 assert not errors,errors;assert page.evaluate("calls.every(c=>c==='/api/status'||c.startsWith('/api/charges?')||c.startsWith('/api/vehicle/')||c.startsWith('/api/operations/'))")
 print('PASS: health, permission, charge math, LED, control gating, 27 responsive checks; only local API requests');b.close()
