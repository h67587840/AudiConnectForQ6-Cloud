"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,driveMappingConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':1000},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);f=root/u.path.lstrip('/')
  if u.hostname=='local.test' and f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(['/api/vehicle/start','/api/vehicle/stop'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;mockResponse.status.climateCommand={command:action,result:'submitting',cloudState:'not_checked'};if(action==='start')mockResponse.status.temperatureCommand={result:'reading',targetC:body.targetTemperatureC};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('let autoReadReady=false','let autoReadReady=true') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()&&!document.getElementById('v706Climate').disabled")
 assert page.locator('#v712ApplyCockpit').is_hidden() and page.locator('#v712ApplyCenter').is_hidden()
 assert page.locator('#v706Climate').is_visible() and page.locator('#v706ClimateStop').is_hidden()

 # Exercise fresh AC/DC, missing/stale fields, and disabled setting action.
 def model(state='充電中',kind='交流 AC',active='已啟用',climate='off',old=0):
  page.evaluate("""([state,kind,active,climate,old])=>{const t=new Date(Date.now()-old).toISOString(),fresh=new Date().toISOString();const f=(id,display,number=null,capturedAt=t)=>({id,group:'energy',display,number,capturedAt,quality:'ok'});mockResponse.snapshot.fields=[f('charging',state),f('charge_type',kind),f('charge_power','7 kW',7),f('charge_remaining','90 分鐘',90),f('climate_target','23°C',23,fresh),...(active?[f('readiness_active',active)]:[])];mockResponse.status.observation.state=climate;mockResponse.status.observation.capturedAt=fresh;update()}""",[state,kind,active,climate,old]);page.wait_for_timeout(300)
 model()
 assert page.locator('#vcIgnition').get_attribute('data-state')=='on'
 assert page.locator('#vcChargeType').inner_text()=='AC'
 assert page.locator('#vcChargingPower').inner_text()=='7 kW'
 assert page.locator('#vcChargingHours').inner_text()=='1 小時 30 分鐘'
 assert re.search(r'\b\d{2}:\d{2}$',page.locator('#vcChargingETA').inner_text())
 assert page.locator('#vcBatteryArc').evaluate('e=>getComputedStyle(e).stroke')=='rgb(67, 209, 138)'
 assert page.locator('#vcChargeCard').is_hidden()
 if os.getenv('V739_PREVIEW'):page.screenshot(path=os.environ['V739_PREVIEW'],full_page=True,animations='disabled')
 for width in [1536,768,390,320]:
  page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(70)
  assert page.locator('#vcBatteryCard').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),width
 model(kind='直流 DC',active='未啟用',climate='on')
 assert page.locator('#vcChargeType').inner_text()=='DC' and page.locator('#vcIgnition').get_attribute('data-state')=='off'
 page.evaluate("document.getElementById('tab-climatecenter').click()")
 assert page.locator('#v732Send').is_disabled()
 page.evaluate("document.getElementById('v732Send').onclick()")
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 model(state='未充電',active=None)
 assert page.locator('#v732Send').is_enabled()
 page.evaluate("document.getElementById('tab-vehicle').click()")
 assert page.locator('#vcChargingInfo').is_hidden() and page.locator('#vcChargeType').is_hidden()
 assert page.locator('#vcIgnition').get_attribute('data-state')=='unknown'
 model(old=1900000)
 assert page.locator('#vcChargingInfo').is_hidden() and page.locator('#vcIgnition').get_attribute('data-state')=='unknown'
 assert not errors,errors
 b.close()
 print('PASS V7.4.0: AC/DC, hours/ETA, ignition true/false/unknown/stale, hidden card, send disabled, mobile')
