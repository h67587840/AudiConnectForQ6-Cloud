"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,accessPinConfigured=True,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False,displayName="example@example.test"),snapshot=dict(savedAt=now,complete=True,fields=[]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':1000},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);f=root/u.path.lstrip('/')
  if u.hostname=='local.test' and f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css','dashboard-v764.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/account/logout'){mockResponse.auth.hasTokens=false;return {ok:true,json:async()=>({loggedOut:true})};}if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(['/api/vehicle/start','/api/vehicle/stop'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;mockResponse.status.climateCommand={command:action,result:'submitting',cloudState:'not_checked'};if(action==='start')mockResponse.status.temperatureCommand={result:'reading',targetC:body.targetTemperatureC};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js','insights.js','dashboard-v764.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('function maybeAutoRead(){','function maybeAutoRead(){return;') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()")


 page.evaluate("""()=>{const f=(id,display,number)=>({id,group:'energy',display,number,capturedAt:new Date(Date.now()-2000).toISOString(),quality:'ok'});mockResponse.snapshot.fields=[f('range','312 km',312),f('charging','充電中',null),f('charge_type','交流 AC',null),f('charge_power','6.7 kW',6.7),f('charge_remaining','135 分鐘',135),f('target_soc','80%',80)];update()}""")
 page.wait_for_function("document.getElementById('vcRange').textContent==='312 km' && document.getElementById('vcBatteryCard').dataset.charging==='true'")
 for width in [1536,768,390,320]:
  page.set_viewport_size({'width':width,'height':950})
  for theme in ['rssport','cockpit','dark','white','racing']:
   page.evaluate("t=>window.audiSelectTheme(t)",theme)
   for sel,value in [('#vcBattery','47%'),('#vcRange','312 km'),('#vcChargeType','AC'),('#vcChargingPower','6.7 kW')]:
    assert page.locator(sel).is_visible() and page.locator(sel).inner_text()==value,(theme,width,sel)
   assert page.locator('.main-metrics').is_hidden(),(theme,width)
   assert page.locator('#vcBatteryFlow').evaluate('e=>getComputedStyle(e).animationName')=='v750-flow'
   for sel in ['#vcBatteryCard','#vcRangeCard']:
    assert page.locator(sel).evaluate('e=>e.scrollWidth<=e.clientWidth+2'),(theme,width,sel)
   print('PASS',theme,width)
 page.evaluate("mockResponse.snapshot.fields.find(x=>x.id==='charge_type').display='直流 DC';update()")
 page.wait_for_function("document.getElementById('vcChargeType').textContent==='DC'")
 for theme in ['rssport','cockpit','dark','white','racing']:
  page.evaluate("t=>window.audiSelectTheme(t)",theme)
  assert page.locator('#vcChargeType').is_visible() and page.locator('#vcChargeType').inner_text()=='DC'
 page.evaluate("mockResponse.snapshot.fields.find(x=>x.id==='charge_type').display='交流 AC';update()")
 page.wait_for_function("document.getElementById('vcChargeType').textContent==='AC'")
 page.set_viewport_size({'width':1536,'height':1000})
 for theme in ['white','dark','racing']:
  page.evaluate("t=>window.audiSelectTheme(t)",theme)
  if os.getenv('V767_PREVIEW_DIR'):page.locator('.vc-cluster').screenshot(path=str(Path(os.environ['V767_PREVIEW_DIR'])/('v767-'+theme+'.png')))
 page.locator('#vcRangeCard').click();assert page.locator('#batterycenter').is_visible()
 page.evaluate("document.getElementById('tab-vehicle').click();mockResponse.snapshot.fields=[];update()")
 page.wait_for_function("document.getElementById('vcRange').textContent==='—'")
 assert page.locator('#vcChargingInfo').is_hidden()
 assert page.locator('#vcRangeCard').is_visible()
 assert not errors,errors
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 b.close()
 print('PASS V7.6.7 theme switch, gauges, AC/charging, mobile, navigation, unknown state, no control POST')
