"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[dict(id=k,group='climate',label=k,display=d,quality='ok',capturedAt=now,number=n) for k,d,n in [('climate_target','21°C',21),('climate_mode','舒適',None),('climatizationAtUnlock','已啟用',None),('windowHeatingEnabled','未啟用',None),('zoneFrontLeftEnabled','已啟用',None),('zoneFrontRightEnabled','未啟用',None),('zoneRearLeftEnabled','已啟用',None),('zoneRearRightEnabled','已啟用',None)]]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':1000},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);f=root/u.path.lstrip('/')
  if u.hostname=='local.test' and f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(['/api/vehicle/start','/api/vehicle/stop','/api/vehicle/temperature'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;mockResponse.status.climateCommand={command:action,result:'submitting',cloudState:'not_checked'};if(action==='start'||action==='temperature')mockResponse.status.temperatureCommand={result:'reading',targetC:body.targetTemperatureC,operationId:mockOp.id};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('let autoReadReady=false','let autoReadReady=true') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()&&!document.getElementById('v706Climate').disabled")
 assert page.locator('#v712ApplyCockpit').is_hidden() and page.locator('#v712ApplyCenter').is_hidden()
 assert page.locator('#v706Climate').is_visible() and page.locator('#v706ClimateStop').is_hidden()

 page.locator('#v706CockpitClimate .v706-climate-heading').click()
 page.wait_for_function("!document.getElementById('v732Master').disabled")
 assert page.locator('#v70ClimateMode').inner_text()=='舒適模式'
 assert page.locator('#v70TempReported').inner_text()=='21°C'
 assert page.locator('.v705-car-art img').evaluate('e=>e.complete&&e.naturalWidth>0')
 assert page.locator('#v732SeatFL').is_checked() and not page.locator('#v732SeatFR').is_checked()
 page.locator('#v732Master').click()
 assert all(not page.locator('#v732Seat'+z).is_checked() for z in ['FL','FR','RL','RR'])
 page.locator('#v732Master').click()
 assert page.locator('#v732SeatFL').is_checked() and not page.locator('#v732SeatFR').is_checked()
 assert page.evaluate('window.selectedClimateSettings()===undefined')
 page.locator('#v732Economy').click();page.locator('#v732SeatFR').click();page.locator('#v732Unlock').click()
 assert page.evaluate('window.selectedClimateSettings()')=={'mode':'economy','frontRight':True,'unlock':False}
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/vehicle/')).length")==0
 if os.getenv('V732_SCREENSHOT'):page.screenshot(path=os.environ['V732_SCREENSHOT'],full_page=True,animations='disabled')
 page.locator('#v732Send').click();page.wait_for_function("mockOp?.command==='temperature'")
 assert page.locator('#v727ClimateProgress').is_visible() and page.locator('#climateConfirmModal').is_hidden()
 assert page.locator('#v727ProgressTitle').inner_text()=='傳送空調設定'
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在讀取原有空調設定'")
 for phase,title in [('submitting','正在傳送設定'),('confirming','正在確認設定')]:
  page.evaluate('p=>{mockResponse.status.temperatureCommand.result=p;mockResponse.status.temperatureCommand.httpStatus=200;mockResponse.status.temperatureCommand.polls=2;return update()}',phase)
  assert page.locator('#v727ProgressState').inner_text()==title
 if os.getenv('V733_SCREENSHOT'):page.screenshot(path=os.environ['V733_SCREENSHOT'],animations='disabled')
 page.evaluate("mockResponse.status.temperatureCommand.result='vehicle_confirmed';mockResponse.status.temperatureCommand.refreshState='reading';update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='設定完成'")
 assert '重新讀取車況' in page.locator('#v727ProgressDetail').inner_text()
 assert page.locator('#v727ProgressBar').is_visible() and page.locator('#v732Send').is_disabled()
 page.wait_for_timeout(3700)
 assert page.locator('#v727ClimateProgress').is_visible(), 'must not close before refresh finishes'
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/temperature').length")==1
 assert page.evaluate("calls.find(x=>x.url==='/api/vehicle/temperature').body.climateSettings")=={'mode':'economy','frontRight':True,'unlock':False}
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start').length")==0
 page.evaluate("mockResponse.status.temperatureCommand.result='vehicle_confirmed';mockResponse.status.temperatureCommand.refreshState='saved';mockResponse.snapshot.fields.find(f=>f.id==='climate_mode').display='economy';mockResponse.snapshot.fields.find(f=>f.id==='zoneFrontRightEnabled').display='已啟用';mockResponse.snapshot.fields.find(f=>f.id==='climatizationAtUnlock').display='未啟用';mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';update()")
 page.wait_for_function("!document.getElementById('v732Master').disabled&&document.getElementById('v732SettingsResult').textContent.includes('車端確認')")
 assert page.locator('#v70ClimateMode').inner_text()=='節能模式'
 assert page.evaluate('window.selectedClimateSettings()===undefined')
 assert '刷新介面' in page.locator('#v727ProgressDetail').inner_text()
 assert page.locator('#v727ProgressIcon').get_attribute('data-state')=='success'
 if os.getenv('V733_SUCCESS'):page.screenshot(path=os.environ['V733_SUCCESS'],animations='disabled')
 page.locator('#v727ClimateProgress').wait_for(state='hidden',timeout=6500)
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/vehicle/')).length")==1
 # Confirmed settings + refresh failure must not claim refresh success or repeat PUT.
 page.locator('#v732Send').click();page.wait_for_function("mockOp?.command==='temperature'&&mockOp.state==='running'")
 page.evaluate("mockResponse.status.temperatureCommand.result='already_set';mockResponse.status.temperatureCommand.refreshState='failed';mockResponse.status.temperatureCommand.refreshError='status_unavailable';mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';update()")
 page.wait_for_function("document.getElementById('v727ProgressDetail').textContent.includes('刷新未完成')")
 assert page.locator('#v727ProgressState').inner_text()=='設定完成'
 assert '不需要重送' in page.locator('#v727ProgressNote').inner_text()
 page.wait_for_timeout(3700);assert page.locator('#v727ClimateProgress').is_visible()
 page.locator('#v727ProgressClose').click()
 # A failed write must not be called a successful setting.
 page.locator('#v732Send').click();page.wait_for_function("mockOp?.command==='temperature'&&mockOp.state==='running'")
 page.evaluate("mockResponse.status.temperatureCommand.result='failed';mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='failed';mockOp.error='temperature_settings_missing';update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='設定未完成'")
 assert page.locator('#v727ProgressIcon').get_attribute('data-state')=='failed'
 page.locator('#v727ProgressClose').click()
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/temperature').length")==3
 page.locator('#v732Comfort').click();page.locator('#v70Climate').click();page.wait_for_function("mockOp?.command==='start'")
 assert page.evaluate("calls.find(x=>x.url==='/api/vehicle/start').body.climateSettings")=={'mode':'comfort'}
 page.evaluate("mockResponse.status.observation.state='on';mockResponse.status.climateCommand={command:'start',result:'already_on',refreshState:'saved'};mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';mockOp.result='already_on';update()")
 page.wait_for_function("document.getElementById('v732SettingsResult').textContent.includes('本次未寫入')")
 assert page.evaluate('window.selectedClimateSettings()')=={'mode':'comfort'}
 page.locator('#v727ProgressClose').click()
 page.evaluate("mockResponse.snapshot.fields=mockResponse.snapshot.fields.filter(f=>f.id!=='zoneRearRightEnabled');update()")
 page.wait_for_function("document.getElementById('v732Master').disabled")
 assert page.locator('#v732SeatRR').is_disabled()
 for theme in ['rssport','cockpit','dark','white','racing']:
  page.evaluate('t=>document.documentElement.dataset.theme=t',theme)
  for width in [1536,390,320]:
   page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(50)
   assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1'),(theme,width)
   assert page.locator('#climatecenter').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),(theme,width)
 assert not errors,errors
 b.close()
print('PASS V7.3.3: settings progress, confirm then refresh, auto close, refresh failure, write failure, no duplicate request; original cutaway, reported mode Chinese, four seats, master restore, draft, standalone PUT only, START patch, already ON retains draft, missing capability, mobile width, JS')
