from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
import mimetypes, os, re
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
def f(id,display,number=None):return dict(id=id,group='energy',label=id,display=display,number=number,quality='ok',capturedAt=now)
response=dict(csrf='test',status=dict(mode='simulation',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=50,batteryAt=now,state='off',capturedAt=now),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[f('battery','50 %',50),f('range','221 km',221),f('charge_power','7 kW',7),f('charging','充電中'),f('plug','已連接'),f('charge_led','綠色'),f('charge_scenario','immediate')]))
old=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
response['snapshot']['fields'].append(f('climate_target','23 °C',23))
response['snapshot']['fields'] += [dict(f('inspection_days','565 天',565),group='maintenance',label='距定期保養',capturedAt=old),dict(f('inspection_km','29600 km',29600),group='maintenance',label='距保養里程',capturedAt=old)]
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':1000},service_workers='block');errors=[];calls=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);path=u.path
  if u.hostname!='local.test':r.abort();return
  if path.startswith('/api/'):
   calls.append((r.request.method,path));r.fulfill(json=response if path=='/api/status' else []);return
  f=root/path.lstrip('/') if path!='/' else root/'index.html'
  if f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.fulfill(status=404,body='')
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate("""r=>{window.mockResponse=r;window.calls=[];window.posts=[];window.accept=false;window.confirm=message=>{window.lastConfirm=message;return accept;};window.fetch=async(url,opts)=>{calls.push([opts?.method||'GET',url]);if(opts?.method==='POST'){const body=JSON.parse(opts.body);posts.push({url,body});return {ok:true,json:async()=>({id:body.requestId,state:'running'})};}if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>({state:'succeeded'})};return {ok:true,json:async()=>url==='/api/status'?mockResponse:url==='/api/camper/history'?[{requestedAt:new Date(Date.parse(mockResponse.snapshot.savedAt)-7200000).toISOString(),startedAt:new Date(Date.parse(mockResponse.snapshot.savedAt)-7200000).toISOString(),endedAt:mockResponse.snapshot.savedAt,state:'completed',capacityKwh:94.9,powerKw:1.2,startSoc:50,endSoc:45,observedHours:2,netEnergyKwh:4.745,modelEnergyKwh:2.4,cycles:4,reason:'manual'},{requestedAt:new Date(Date.parse(mockResponse.snapshot.savedAt)-86400000).toISOString(),state:'interrupted',capacityKwh:94.9,powerKw:1.2},{requestedAt:new Date(Date.parse(mockResponse.snapshot.savedAt)-172800000).toISOString(),startedAt:new Date(Date.parse(mockResponse.snapshot.savedAt)-172800000).toISOString(),endedAt:new Date(Date.parse(mockResponse.snapshot.savedAt)-169200000).toISOString(),state:'completed',startSoc:40,endSoc:43,observedHours:1,netEnergyKwh:-2.847,modelEnergyKwh:1.2,capacityKwh:94.9,powerKw:1.2}]:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});location.hash='smart';}""",response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js']:page.add_script_tag(content=(root/name).read_text())
 page.set_default_timeout(3500)
 page.wait_for_function("document.querySelector('#v3Soc').textContent==='50%'")



 page.locator('#tab-camper').click()
 page.wait_for_function("document.querySelector('#camp53Count').textContent==='3'")
 assert page.locator('#camp53Completed').inner_text()=='2'
 assert page.locator('#camp53NetTotal').inner_text()=='4.75 kWh'
 assert '服務中斷' in page.locator('#camp53Rows').inner_text()
 assert '淨增加' in page.locator('#camp53Rows').inner_text()
 assert page.locator('#v3CampTime').inner_text()=='02:00:00'
 assert page.locator('#v3CampSoc').inner_text()=='50%'
 assert page.locator('#camp3Temp').inner_text()=='23 °C'
 assert page.locator('.camp51-card').count()==6
 assert page.locator('#camp51SocBar').evaluate('e=>e.value')==50
 assert page.locator('#camp52Settings').evaluate("e=>!!(e.compareDocumentPosition(document.querySelector('#camp52Standby'))&Node.DOCUMENT_POSITION_FOLLOWING)")
 assert not page.locator('#camp52Settings').evaluate('e=>e.open')
 assert not page.locator('#hours').is_visible()
 assert page.locator('#camp3Load').inner_text()=='1.2 kW（預設）'
 page.locator('#camp54LoadCard').click()
 assert page.locator('#scLoad').is_visible()
 assert page.locator('#scLoad').evaluate('e=>e===document.activeElement')
 assert page.locator('#camp54LoadCard').get_attribute('aria-expanded')=='true'
 page.locator('#scLoad').fill('2.0')
 assert page.locator('#camp3Load').inner_text()=='2.0 kW（自訂）'
 page.locator('#scLoad').fill('1.2')
 assert page.locator('#camp3Load').inner_text()=='1.2 kW（預設）'
 page.locator('#camp52GoStandby').click()
 assert page.locator('#camp54LoadCard').get_attribute('aria-expanded')=='false'
 page.locator('#camp54LoadCard').focus();page.keyboard.press('Enter')
 assert page.locator('#scLoad').evaluate('e=>e===document.activeElement')
 page.locator('#camp52GoStandby').click()
 assert page.evaluate('posts.length')==0
 page.locator('#camp52SettingsSummary').click();assert page.locator('#hours').is_visible()
 page.locator('#camp52SettingsSummary').click();assert not page.locator('#hours').is_visible()
 page.locator('#camp52GoSettings').click();assert page.locator('#hours').is_visible()
 page.locator('#camp53Capacity').fill('90');assert page.locator('#scCapacity').input_value()=='90'
 page.locator('#camp53Capacity').fill('94.9');assert page.locator('#scCapacity').input_value()=='94.9'
 page.evaluate('''()=>{document.querySelector('#scCapacity').value='92';document.querySelector('#scCapacity').dispatchEvent(new Event('input',{bubbles:true}));}''');assert page.locator('#camp53Capacity').input_value()=='92'
 page.locator('#camp53Capacity').fill('94.9')
 page.locator('#hours').fill('3')
 page.locator('#camp52GoStandby').click();assert not page.locator('#hours').is_visible();assert page.locator('#camp52Standby').evaluate('e=>e===document.activeElement')
 page.evaluate('()=>update()');assert not page.locator('#camp52Settings').evaluate('e=>e.open')
 page.locator('#camp52GoSettings').click();assert page.locator('#hours').input_value()=='3'
 assert page.evaluate('posts.length')==0
 page.locator('#hours').fill('24')
 assert page.locator('#v3CampTime').inner_text()=='15:49:00',page.locator('#v3CampTime').inner_text()
 page.locator('#threshold').fill('50');assert page.locator('#v3CampTime').inner_text()=='00:00:00'
 page.locator('#threshold').fill('30');page.locator('#hours').fill('8')
 page.evaluate("()=>{mockResponse.status.observation.batteryAt=new Date(Date.now()-3600000).toISOString();return update()}")
 assert page.locator('#v3CampSoc').inner_text()=='50%';assert '較舊' in page.locator('#camp51EstimateNote').inner_text()
 page.evaluate("()=>{mockResponse.status.camper={active:true,phase:'running',cycles:1,totalMinutes:480,minBatteryPercent:30,sessionId:'abc',remainingSeconds:24000};return update()}")
 assert '電量限制待確認' in page.locator('#camp51EstimateNote').inner_text();assert page.locator('#v3CampTime').inner_text()=='06:40:00'
 page.evaluate("()=>{mockResponse.status.observation.batteryAt=new Date(Date.now()-1000).toISOString();mockResponse.status.observation.battery=31;return update()}")
 assert page.locator('#v3CampTime').inner_text()=='00:47:27',page.locator('#v3CampTime').inner_text()
 page.evaluate("()=>{mockResponse.status.observation.battery=50;mockResponse.status.camper={active:false,phase:'idle',cycles:0};return update()}")
 page.locator('#hours').fill('8')
 assert page.locator('#v3CampTime').inner_text()=='08:00:00'
 page.locator('#camp52GoStandby').click()
 for width,height in [(1280,900),(768,768),(390,844),(320,568)]:
  page.set_viewport_size({'width':width,'height':height})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
   assert page.locator('.camp51-hero img').evaluate('e=>e.complete&&e.naturalWidth>0')
  if width in [1280,390]:
   page.evaluate("document.querySelector('#camper').scrollIntoView()")
   page.locator('#camper').screenshot(path='/mnt/data/Audi_V54_'+('desktop' if width==1280 else 'mobile')+'.png',animations='disabled')
 page.set_viewport_size({'width':1280,'height':900});page.locator('#camp52GoSettings').click();page.locator('#camp52Settings').screenshot(path='/mnt/data/Audi_V54_settings.png',animations='disabled')
 page.locator('#camp53History').screenshot(path='/mnt/data/Audi_V54_history.png',animations='disabled')
 assert not errors,errors
 assert page.evaluate('posts.length')==0
 print('PASS: default collapsed, capacity sync, session history rendering, shared SOC, estimates, 20 responsive layouts; zero control POST')
 b.close()
