from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
import mimetypes, os, re
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
def f(id,display,number=None):return dict(id=id,group='energy',label=id,display=display,number=number,quality='ok',capturedAt=now)
response=dict(csrf='test',status=dict(mode='simulation',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=50,batteryAt=now,state='off',capturedAt=now),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[f('battery','50 %',50),f('range','221 km',221),f('charge_power','7 kW',7),f('charging','充電中'),f('plug','已連接'),f('charge_led','綠色'),f('charge_scenario','immediate')]))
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
 page.evaluate("""r=>{window.mockResponse=r;window.calls=[];window.fetch=async(url,opts)=>{calls.push([opts?.method||'GET',url]);return {ok:true,json:async()=>url==='/api/status'?mockResponse:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});location.hash='camper';}""",response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js']:page.add_script_tag(content=(root/name).read_text())
 page.wait_for_function("document.querySelector('#energy .energy-summary-main')!==null")
 assert page.locator('#tab-energy').count()==0
 assert page.locator('.dashboard-tabs [role=tab]').count()==10
 assert page.locator('#tab-batterycenter + #tab-camper').count()==1
 assert page.locator('#tab-camper').inner_text()=='智慧露營 3.0'
 assert page.locator('#tab-charges').inner_text()=='充電能源分析'
 assert page.locator('#camper').is_visible() and not page.locator('#batterycenter').is_visible()
 assert page.locator('#batterycenter #camper').count()==0
 assert page.locator('#camper #camperStart').count()==1 and page.locator('#camper #camperStop').count()==1
 page.locator('#camp3Night').click();assert page.locator('html').evaluate("e=>e.classList.contains('sc-night')")
 page.locator('#camp3Night').click();assert not page.locator('html').evaluate("e=>e.classList.contains('sc-night')")
 page.locator('#camper [data-vc-section=scCapacity]').click();assert page.locator('#scCapacity').evaluate('e=>e===document.activeElement')
 page.locator('#scCapacity').fill('94.9');assert '31.63' in page.locator('#scCost').inner_text()
 page.locator('#tab-vehicle').click();page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.locator('#vcClimateCard').click();assert page.locator('#vehicleClimateSection').is_visible() and not page.locator('#camper').is_visible()
 page.locator('#tab-vehicle').click();page.locator('#vcChargeCard').click();assert page.locator('#energy').is_visible()
 page.locator('#tab-vehicle').click();page.locator('#vcCampCard').click();assert page.locator('#camper').is_visible()
 for hash,tab in [('#energy','batterycenter'),('#camper','camper'),('#batterycenter','batterycenter')]:
  page.evaluate('(h)=>location.hash=h',hash);page.wait_for_function("id=>document.querySelector('#tab-'+id).getAttribute('aria-selected')==='true'",arg=tab)
 page.locator('#tab-camper').click()
 page.evaluate("""()=>{Object.assign(mockResponse.status.camper,{sessionId:'test-camp',phase:'running',active:true,totalMinutes:480,minBatteryPercent:30,cycles:1,remainingSeconds:24138,roundRemainingSeconds:1200});mockResponse.status.observation.state='on';mockResponse.snapshot.fields.push({id:'climate_target',label:'空調設定溫度',group:'climate',display:'23 °C',quality:'ok',capturedAt:mockResponse.snapshot.savedAt});}""")
 page.wait_for_function("document.querySelector('#v3CampTime').textContent==='06:42:18'")
 assert page.locator('#camp3Temp').inner_text()=='23 °C'
 assert page.locator('#camp3Threshold').inner_text()=='30%'
 assert page.locator('#v3CampEstimate').inner_text().startswith('距電量門檻約 15.8')
 assert page.locator('#camp3EndSoc').inner_text().startswith('41.5%')
 assert page.locator('#camperStop').is_enabled()
 page.evaluate("mockResponse.status.camper.cycles=2")
 page.wait_for_function("document.querySelector('#camp3Log').textContent.includes('已確認運作次數：2')")
 for width in [1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
   assert page.locator('#camper').is_visible() and not page.locator('#energy').is_visible()
 page.set_viewport_size({'width':1280,'height':1000});page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("document.querySelector('.camp3-hero img').naturalWidth>0")
 if os.getenv('AUDI_SCREENSHOT'):page.locator('#camper').screenshot(path=os.environ['AUDI_SCREENSHOT'])
 page.set_viewport_size({'width':390,'height':1000})
 if os.getenv('AUDI_MOBILE'):page.locator('#camper').screenshot(path=os.environ['AUDI_MOBILE'])
 page.evaluate("mockResponse.status.observation.batteryAt='2000-01-01T00:00:00Z'")
 page.wait_for_function("document.querySelector('#v3CampSoc').textContent==='—'")
 assert page.locator('#camp3EndSoc').inner_text()=='—'
 page.locator('#tab-batterycenter').click()
 assert page.locator('#v3Soc').inner_text()=='50%'
 assert '較舊資料' in page.locator('#v3SocStamp').inner_text()
 assert page.locator('#v3SocGauge').get_attribute('data-state')=='stale'
 assert page.locator('[data-soc-cell]').evaluate_all("es=>es.map(e=>+e.getAttribute('width'))")==[13]*10+[0]*10
 page.evaluate("mockResponse.status.observation.batteryAt=new Date().toISOString();mockResponse.status.observation.battery=73")
 page.wait_for_function("document.querySelector('#v3Soc').textContent==='73%'")
 assert page.locator('#v3Soc').inner_text()==page.locator('#battery').text_content()
 assert '30 分鐘內回報' in page.locator('#v3SocStamp').inner_text()
 assert page.locator('#v3SocGauge').get_attribute('data-state')=='fresh'
 widths=page.locator('[data-soc-cell]').evaluate_all("es=>es.map(e=>+e.getAttribute('width'))")
 assert widths[:14]==[13]*14 and abs(widths[14]-7.8)<1e-8 and widths[15:]==[0]*5
 for width in [1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
   assert page.locator('#v3SocGauge').is_visible()
   assert page.locator('#v3SocGauge svg').evaluate('e=>e.getBoundingClientRect().width<=e.parentElement.getBoundingClientRect().width+1')
 page.set_viewport_size({'width':1280,'height':1000});page.evaluate("document.documentElement.dataset.theme='rssport';mockResponse.status.observation.battery=50")
 page.wait_for_function("document.querySelector('#v3Soc').textContent==='50%'")
 if os.getenv('AUDI_GAUGE_SCREENSHOT'):page.locator('#energy .energy-summary-main').screenshot(path=os.environ['AUDI_GAUGE_SCREENSHOT'])
 page.evaluate('mockResponse.status.observation.battery=100')
 page.wait_for_function("document.querySelector('#v3Soc').textContent==='100%'")
 assert page.locator('[data-soc-cell]').evaluate_all("es=>es.map(e=>+e.getAttribute('width'))")==[13]*20
 page.evaluate("mockResponse.status.observation.battery=0")
 page.wait_for_function("document.querySelector('#v3Soc').textContent==='0%'")
 assert page.locator('#v3SocGauge').get_attribute('data-state')=='fresh'
 assert page.locator('[data-soc-cell]').evaluate_all("es=>es.map(e=>+e.getAttribute('width'))")==[0]*20
 page.evaluate("mockResponse.status.observation.battery=null")
 page.wait_for_function("document.querySelector('#v3Soc').textContent==='—'")
 assert page.locator('#v3SocGauge').get_attribute('data-state')=='unknown'
 assert page.locator('[data-soc-cell]').evaluate_all("es=>es.map(e=>+e.getAttribute('width'))")==[0]*20
 assert not errors,errors
 assert not any(method=='POST' for method,path in page.evaluate('calls')),page.evaluate('calls')
 print('PASS: independent camping, shortcuts, legacy hashes, active countdown, estimates, event log, stale SOC, 20 responsive checks, last reported SOC, fresh SOC, zero and missing SOC, no vehicle POSTs')
 b.close()
