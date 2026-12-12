"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,accessPinConfigured=True,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,driveMappingConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':1000},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);f=root/u.path.lstrip('/')
  if u.hostname=='local.test' and f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(['/api/vehicle/charge_target','/api/vehicle/flash','/api/vehicle/horn'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'succeeded',result:action==='horn'?'horn_cloud_confirmed':action==='flash'?'flash_cloud_confirmed':'charge_target_confirmed'};if(['flash','horn'].includes(action)){mockOp.state='running';mockResponse.status.busy=true;mockResponse.status.operationId=body.requestId;mockResponse.status.flashView={operationId:body.requestId,stage:'preflight'};}if(action==='charge_target'){const f=mockResponse.snapshot.fields.find(f=>f.id==='target_soc');f.number=body.targetSoc;f.display=body.targetSoc+'%';f.capturedAt=new Date().toISOString();}return {ok:true,json:async()=>structuredClone(mockOp)};}if(['/api/vehicle/start','/api/vehicle/stop'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;mockResponse.status.climateCommand={command:action,result:'submitting',cloudState:'not_checked'};if(action==='start')mockResponse.status.temperatureCommand={result:'reading',targetC:body.targetTemperatureC};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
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
 assert page.locator('#vcChargeType').inner_text()=='AC'
 assert page.locator('#vcChargingHours').inner_text()=='1 小時 30 分鐘'
 assert page.locator('#vcLockCard').is_hidden() and page.locator('#vehicleFunctions').is_hidden()
 assert page.locator('#v713LockCockpit').is_visible() and page.locator('#vcGuardArm').is_visible()
 assert page.locator('#vcIgnition').count()==0
 page.evaluate("""()=>{const now=new Date().toISOString();mockResponse.snapshot.fields.push({id:'door_lock',group:'access',label:'車門鎖',display:'已上鎖',quality:'ok',capturedAt:now},{id:'battery_care',group:'settings',label:'電池保護模式',display:'已啟用',quality:'ok',capturedAt:now},{id:'ac_current',group:'settings',label:'交流充電電流限制',display:'最大',quality:'ok',capturedAt:now},{id:'profile_name',group:'settings',label:'充電地點名稱',display:'Home',quality:'ok',capturedAt:now},{id:'climatisationWithoutExternalPower',group:'settings',label:'允許未接外部電源時使用空調',display:'已啟用',quality:'ok',capturedAt:now});update()}""");page.wait_for_timeout(350)
 assert page.locator('#v713LockCockpit').get_attribute('data-action')=='unlock'
 assert page.locator('#v713LockCockpit').get_attribute('data-lock-state')=='locked'
 assert page.locator('#v713LockCockpit').is_enabled()
 assert '已上鎖' in page.locator('#v713LockCockpit').get_attribute('title')
 assert page.locator('#vehicle .remote-pending').count()==0 and page.locator('#diagnostics .remote-pending').count()==1
 for width in [1536,768,390,320]:
  page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(80)
  assert page.locator('.vc-car-bottom').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),width
  assert page.locator('#v713LockCockpit').is_visible()
 page.set_viewport_size({'width':1536,'height':1000});page.wait_for_timeout(100)
 if os.getenv('V741_PREVIEW'):page.screenshot(path=os.environ['V741_PREVIEW'],full_page=True,animations='disabled')
 # Missing parking coordinate blocks flash; add a reported pair and verify exact POST.
 assert page.locator('#v742Flash').is_disabled()
 page.evaluate("""()=>{const t=new Date().toISOString();mockResponse.snapshot.fields.push({id:'position_lat',group:'position',path:'/data/parkingposition/data/lat',number:24,quality:'ok',capturedAt:t},{id:'position_lon',group:'position',path:'/data/parkingposition/data/lon',number:120,quality:'ok',capturedAt:t},{id:'target_soc',group:'energy',path:'/data/selectivestatus/charging/chargingSettings/value/targetSOC_pct',display:'80%',number:80,quality:'ok',capturedAt:t});update()}""")
 page.wait_for_function("!document.getElementById('v742Flash').disabled")
 assert page.locator('#v713LockCockpit + #v742Flash + #v756Horn + #vcGuardArm').count()==1
 if os.getenv('V742_PREVIEW'):page.screenshot(path=os.environ['V742_PREVIEW'],full_page=True,animations='disabled')
 native=[]
 reject=[False]
 page.on('dialog',lambda d:(native.append(d.type),d.dismiss() if reject[0] else d.accept()))
 page.locator('#v742Flash').click()
 page.wait_for_function("document.getElementById('v742ActionDialog').open&&mockOp?.state==='running'")
 assert not native,native
 assert page.locator('#v755FlashProgress').is_visible()
 assert page.locator('#v749RestartSteps').is_hidden()
 assert page.locator('#v755FlashIcon').get_attribute('data-state')=='pending'
 assert page.locator('#v755FlashIcon').evaluate("e=>getComputedStyle(e).animationName")=='read-spin'
 assert page.locator('#v742Flash').is_disabled()
 for i,stage in enumerate(['parking','submitting','confirming','refreshing'],1):
  page.evaluate("s=>{mockResponse.status.flashView.stage=s;update()}",stage)
  page.wait_for_function("i=>document.querySelectorAll('#v755FlashSteps li')[i].dataset.state==='active'",arg=i)
 if os.getenv('V755_PROGRESS'):page.locator('#v742ActionDialog').screenshot(path=os.environ['V755_PROGRESS'],animations='disabled')
 page.evaluate("mockResponse.status.flashView.refreshState='saved';mockResponse.status.busy=false;mockOp.state='succeeded';update()")
 page.wait_for_function("document.getElementById('v755FlashState').textContent==='已閃燈'")
 assert page.locator('#v755FlashIcon').get_attribute('data-state')=='success'
 assert page.locator('#v755FlashSteps li[data-state=done]').count()==5
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/flash').length")==1
 assert page.evaluate("calls.find(x=>x.url==='/api/vehicle/flash').body.confirmedParked")
 if os.getenv('V755_SUCCESS'):page.locator('#v742ActionDialog').screenshot(path=os.environ['V755_SUCCESS'],animations='disabled')
 page.locator('#v742ActionClose').click()
 assert page.locator('#v742Flash').is_disabled()
 # Mock clock cooldown expiry only, not real vehicle command.
 page.evaluate("v742LastFlash=0;render()")
 page.locator('#v742Flash').click()
 page.wait_for_function("mockOp?.state==='running'&&document.getElementById('v755FlashState').textContent==='執行中'")
 page.evaluate("mockResponse.status.flashView.stage='confirming';mockResponse.status.busy=false;mockOp.state='outcome_unknown';mockOp.error='flash_unconfirmed';update()")
 page.wait_for_function("document.getElementById('v755FlashState').textContent==='閃燈結果未確認'")
 assert page.locator('#v755FlashIcon').get_attribute('data-state')=='unknown'
 assert page.locator('#v742ActionDialog').is_visible()
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/flash').length")==2
 page.locator('#v742ActionClose').click()
 page.evaluate("v742LastFlash=0;render()")
 page.locator('#v742Flash').click()
 page.wait_for_function("mockOp?.state==='running'&&document.getElementById('v755FlashState').textContent==='執行中'")
 page.evaluate("mockResponse.status.flashView.stage='parking';mockResponse.status.busy=false;mockOp.state='failed';mockOp.error='parking_position_missing';update()")
 page.wait_for_function("document.getElementById('v755FlashState').textContent==='閃燈失敗'")
 assert page.locator('#v755FlashIcon').get_attribute('data-state')=='failed'
 assert page.locator('#v742ActionMessage').inner_text().find('停車座標')>=0
 page.locator('#v742ActionClose').click()
 # Horn shares cooldown with flash, requires confirmation, and has distinct success.
 assert page.locator('#v756Horn').is_disabled()
 page.evaluate("v742LastFlash=0;render()")
 reject[0]=True
 page.locator('#v756Horn').click()
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/horn').length")==0
 assert not page.locator('#v742ActionDialog').is_visible()
 reject[0]=False
 page.locator('#v756Horn').click()
 page.wait_for_function("mockOp?.command==='horn'&&mockOp.state==='running'")
 assert page.locator('#v742Flash').is_disabled() and page.locator('#v756Horn').is_disabled()
 assert '鳴笛' in page.locator('#v755FlashSteps li').nth(2).inner_text()
 assert page.locator('#v755FlashIcon').evaluate("e=>getComputedStyle(e).animationName")=='read-spin'
 page.evaluate("mockResponse.status.flashView.stage='confirming';update()")
 page.wait_for_function("document.querySelectorAll('#v755FlashSteps li')[3].dataset.state==='active'")
 page.evaluate("mockResponse.status.flashView.stage='refreshing';mockResponse.status.flashView.refreshState='saved';mockResponse.status.busy=false;mockOp.state='succeeded';update()")
 page.wait_for_function("document.getElementById('v755FlashState').textContent==='鳴笛指令成功'")
 assert page.locator('#v749ActionCountdown').is_visible()
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/horn').length")==1
 assert page.evaluate("calls.find(x=>x.url==='/api/vehicle/horn').body.confirmedParked")
 if os.getenv('V756_SUCCESS'):page.locator('#v742ActionDialog').screenshot(path=os.environ['V756_SUCCESS'],animations='disabled')
 page.wait_for_function("!document.getElementById('v742ActionDialog').open",timeout=7000)
 page.evaluate("v742LastFlash=0;render()")
 page.locator('#v756Horn').click()
 page.wait_for_function("mockOp?.command==='horn'&&mockOp.state==='running'")
 page.evaluate("mockResponse.status.flashView.stage='confirming';mockResponse.status.busy=false;mockOp.state='outcome_unknown';mockOp.error='horn_unconfirmed';update()")
 page.wait_for_function("document.getElementById('v755FlashState').textContent==='鳴笛結果未確認'")
 assert page.locator('#v749ActionCountdown').is_hidden()
 assert page.locator('#v742ActionDialog').is_visible()
 page.locator('#v742ActionClose').click()
 page.evaluate("document.getElementById('tab-batterycenter').click()")
 page.locator('#energyFields summary').click()
 page.locator('#v742Target').fill('10')
 assert page.locator('#v742TargetSend').is_disabled()
 page.locator('#v742Target').fill('85')
 assert page.locator('#v742TargetSend').is_enabled()
 page.locator('#v742TargetSend').click()
 page.wait_for_function("document.getElementById('v742ActionMessage').textContent.includes('新車端回報')")
 assert page.evaluate("calls.find(x=>x.url==='/api/vehicle/charge_target').body.targetSoc")==85
 assert page.locator('#v755FlashProgress').is_hidden()
 page.locator('#v742ActionClose').click()
 assert not errors,errors
 b.close()
 print('PASS V7.5.6: horn confirmation, success auto-close, unknown, shared cooldown; flash progress, spinner, success, unknown, failure, cooldown, no native confirmation, charge target regression')
