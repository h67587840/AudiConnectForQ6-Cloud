from pathlib import Path
from playwright.sync_api import sync_playwright
import re
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html=re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(p/'index.html').read_text())
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html);page.add_style_tag(content=(p/'site.css').read_text());page.evaluate('''()=>{window.calls=[];window.ready=true;const now=new Date().toISOString();const f=(id,group,display,label=id,number=null)=>({id,group,display,label,number,quality:'ok',capturedAt:now});window.fetch=async(url,opts)=>{calls.push(url);if(url.startsWith('/api/charges?'))return {ok:true,json:async()=>({records:[{at:'2026-12-01T00:00:00Z',state:'charging',powerKw:7,soc:55,type:'AC'},{at:'2026-12-01T00:30:00Z',state:'charging',powerKw:7,soc:60,type:'AC'}],truncated:false})};return {ok:true,json:async()=>({csrf:'test',status:{mode:'live',controlsEnabled:false,vehicleConfigured:true,busy:false,recoveryRequired:false,observation:{battery:60,batteryAt:now,state:'off'},camper:{phase:'idle',active:false,cycles:0}},auth:{hasTokens:ready,blocked:false},snapshot:{savedAt:now,complete:false,fields:[f('health_warnings','health','空回報（無法確認健康狀態）'),f('capability_count','health','67'),f('capability_0','capabilities','允許停用 · 狀態：未知','climatisation'),f('capability_expiry_0','capability_expiry','2028-01-01'),f('climate_mode','climate','舒適'),f('charging','energy','充電中'),f('plug','energy','已連接'),f('charge_led','energy','綠色'),f('charge_scenario','energy','immediate'),f('battery','energy','60 %','電池電量',60)]}})}};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}})}''')
 for s in ['theme.js','app.js','tabs.js','insights.js']:page.add_script_tag(content=(p/s).read_text())
 page.wait_for_function("document.querySelector('#auth').textContent==='歡迎回來'")
 page.locator('#tab-health').click();page.wait_for_function("document.querySelector('#capRows').textContent.includes('climatisation')");assert '67' in page.locator('#healthCards').inner_text();assert '期限未過' in page.locator('#capRows').inner_text()
 page.locator('#tab-charges').click();page.wait_for_function("document.querySelector('#chargeStats').textContent.includes('3.5 kWh')");assert '8.05 元' in page.locator('#chargeStats').inner_text();assert page.locator('#chargePrice').input_value()=='2.3'
 page.locator('#tab-controls').click();assert page.locator('[data-control=start]').is_disabled();assert page.locator('[data-control=read]').is_enabled();assert page.locator('#pendingControls button:enabled').count()==0;assert 'climatisation' in page.locator('#controlClimate').inner_text()
 page.locator('#tab-guard').click();assert page.locator('.charge-port-led.led-green.led-active').count()==1
 for width in [1280,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  for theme in ['white','dark','racing']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   for panel in ['health','charges','controls']:
    page.locator('#tab-'+panel).click();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme,panel)
 page.set_viewport_size({'width':1280,'height':900});page.evaluate("document.documentElement.dataset.theme='dark'");page.locator('#tab-charges').click();page.wait_for_function("document.querySelector('#chargeStats').textContent.includes('3.5 kWh')");page.locator('#charges').screenshot(path='/mnt/data/AudiConnect_v2.2.0_Charging_Preview.png')
 page.locator('#tab-health').click();page.locator('#health').screenshot(path='/mnt/data/AudiConnect_v2.2.0_Health_Preview.png')
 page.locator('#tab-controls').click();page.locator('#controls').screenshot(path='/mnt/data/AudiConnect_v2.2.0_Controls_Preview.png')
 assert not errors,errors;assert page.evaluate("calls.every(c=>c==='/api/status'||c.startsWith('/api/charges?'))")
 print('PASS: health, permission, charge math, LED, control gating, 27 responsive checks; only local API requests');b.close()
