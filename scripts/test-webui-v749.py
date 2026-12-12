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
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(url==='/api/vehicle/restart'&&opts?.method==='POST'){mockOp={id:body.requestId,command:'restart',state:mockResponse.restartUnknown?'outcome_unknown':'succeeded',result:'restart_confirmed',error:mockResponse.restartUnknown?'vehicle_confirmation_timeout':null};mockResponse.status.restartView={operationId:body.requestId,beforeMinutes:15,afterMinutes:mockResponse.restartUnknown?null:mockResponse.sameTimer?15:30,stage:mockResponse.restartUnknown?'stopping':'confirmed',timerExtended:!mockResponse.sameTimer&&!mockResponse.restartUnknown,stopAt:mockResponse.restartUnknown?null:new Date(Date.now()-30000).toISOString(),beforeAt:new Date(Date.now()-60000).toISOString(),afterAt:new Date().toISOString()};mockResponse.status.climateCommand={command:mockResponse.restartUnknown?'stop':'restart',cloudState:'successful',polls:3,refreshState:mockResponse.refreshFailed?'failed':'saved',refreshError:mockResponse.refreshFailed?'status_unavailable':null};mockResponse.status.observation.remainingMinutes=mockResponse.restartUnknown?14:mockResponse.sameTimer?15:30;mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.recoveryRequired=!!mockResponse.restartUnknown;if(mockResponse.progressTest){window.finalRestartOp=structuredClone(mockOp);window.finalRestartView=structuredClone(mockResponse.status.restartView);mockOp.state='running';mockResponse.status.busy=true;mockResponse.status.operationId=body.requestId;mockResponse.status.restartView.stage='stopping';mockResponse.status.climateCommand.refreshState=null;}return {ok:true,json:async()=>structuredClone(mockOp)};}if(['/api/vehicle/charge_target','/api/vehicle/flash'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'succeeded',result:action==='flash'?'flash_cloud_confirmed':'charge_target_confirmed'};if(action==='charge_target'){const f=mockResponse.snapshot.fields.find(f=>f.id==='target_soc');f.number=body.targetSoc;f.display=body.targetSoc+'%';f.capturedAt=new Date().toISOString();}return {ok:true,json:async()=>structuredClone(mockOp)};}if(['/api/vehicle/start','/api/vehicle/stop'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;mockResponse.status.climateCommand={command:action,result:'submitting',cloudState:'not_checked'};if(action==='start')mockResponse.status.temperatureCommand={result:'reading',targetC:body.targetTemperatureC};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('let autoReadReady=false','let autoReadReady=true') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()&&!document.getElementById('v706Climate').disabled")
 assert page.locator('#v712ApplyCockpit').is_hidden() and page.locator('#v712ApplyCenter').is_hidden()
 assert page.locator('#v706Climate').is_visible() and page.locator('#v706ClimateStop').is_hidden()
 assert page.locator('#v744RestartCockpit').is_hidden()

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
 assert page.locator('#v713LockCockpit + #v742Flash + #vcGuardArm').count()==1
 if os.getenv('V742_PREVIEW'):page.screenshot(path=os.environ['V742_PREVIEW'],full_page=True,animations='disabled')
 def accept_dialog(d):d.accept()
 page.on('dialog',accept_dialog)
 page.locator('#v742Flash').click()
 page.wait_for_function("document.getElementById('v742ActionMessage').textContent.includes('目視確認')")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/flash').length")==1
 assert page.evaluate("calls.find(x=>x.url==='/api/vehicle/flash').body.confirmedParked")
 page.locator('#v742ActionClose').click()
 assert page.locator('#v742Flash').is_disabled()
 page.evaluate("document.getElementById('tab-batterycenter').click()")
 page.locator('#energyFields summary').click()
 page.locator('#v742Target').fill('10')
 assert page.locator('#v742TargetSend').is_disabled()
 page.locator('#v742Target').fill('85')
 assert page.locator('#v742TargetSend').is_enabled()
 page.locator('#v742TargetSend').click()
 page.wait_for_function("document.getElementById('v742ActionMessage').textContent.includes('新車端回報')")
 assert page.evaluate("calls.find(x=>x.url==='/api/vehicle/charge_target').body.targetSoc")==85
 page.locator('#v742ActionClose').click()
 page.evaluate("document.getElementById('tab-climatecenter').click()")
 assert page.locator('#v743Restart').is_hidden()
 page.evaluate("""()=>{let o=mockResponse.status.observation;o.state='on';o.remainingMinutes=15;o.capturedAt=new Date().toISOString();o.driveState='unknown';update()}""")
 page.wait_for_function("!document.getElementById('v743Restart').disabled")
 assert page.locator('#v743Restart').is_visible()
 page.evaluate("document.getElementById('tab-vehicle').click()")
 assert page.locator('#v744RestartCockpit').is_visible() and page.locator('#v744RestartCockpit').is_enabled()
 assert page.locator('#v706Climate').is_hidden() and page.locator('#v706ClimateStop').is_visible()
 assert page.locator('#v744RestartCockpit + #v706ClimateStop').count()==1
 for width in [1536,768,390,320]:
  page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(100)
  assert page.locator('#v744RestartCockpit').evaluate('e=>e.parentElement.scrollWidth<=e.parentElement.clientWidth+2'),width
  assert page.locator('#v744RestartCockpit').is_visible()
 page.set_viewport_size({'width':1536,'height':1000});page.wait_for_timeout(100)
 if os.getenv('V744_PREVIEW'):page.locator('#vehicle .v716-climate-body').screenshot(path=os.environ['V744_PREVIEW'],animations='disabled')
 # Safety and shared handler: camper/other operation prevent both entry points.
 page.evaluate("status.camper.active=true;render()")
 assert page.locator('#v744RestartCockpit').is_disabled() and page.locator('#v743Restart').is_disabled()
 page.evaluate("status.camper.active=false;status.busy=true;render()")
 assert page.locator('#v744RestartCockpit').is_disabled() and page.locator('#v743Restart').is_disabled()
 page.evaluate("status.busy=false;render()")
 # No confirmation, same modal displays actual stop/start/read steps.
 page.remove_listener('dialog', accept_dialog)
 unexpected=[]
 def unexpected_dialog(d):
  unexpected.append(d.message);d.dismiss()
 page.on('dialog',unexpected_dialog)
 assert page.locator('#v744RestartCockpit').inner_text().strip()=='重啟空調'
 assert page.locator('#v743Restart').inner_text().strip()=='重啟空調'
 page.evaluate('mockResponse.progressTest=true')
 page.locator('#v744RestartCockpit').click()
 page.wait_for_function("document.getElementById('v742ActionMessage').textContent.includes('等待車端 OFF')")
 assert page.locator('#v749RestartSteps li').nth(1).get_attribute('data-state')=='active'
 page.evaluate("mockResponse.status.restartView.stage='starting';update()")
 page.wait_for_function("document.getElementById('v742ActionMessage').textContent.includes('等待車端 ON')")
 assert page.locator('#v749RestartSteps li').nth(2).get_attribute('data-state')=='active'
 page.evaluate("mockResponse.status.restartView.stage='confirmed';mockResponse.status.climateCommand.refreshState='reading';update()")
 page.wait_for_function("document.getElementById('v742ActionMessage').textContent.includes('正在讀取車況')")
 assert page.locator('#v749RestartSteps li').nth(3).get_attribute('data-state')=='active'
 assert page.locator('#v749ActionCountdown').is_hidden()
 page.evaluate("mockResponse.status.restartView=finalRestartView;mockResponse.status.climateCommand.refreshState='saved';mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp=finalRestartOp;mockResponse.progressTest=false;update()")
 page.wait_for_function("document.getElementById('v749ActionCountdown').hidden===false")
 assert '執行成功' in page.locator('#v742ActionMessage').inner_text()
 assert '車況讀取完成' in page.locator('#v742ActionMessage').inner_text()
 assert page.locator('#v742ActionDialog').is_visible()
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/read').length")==0
 assert '續接前 15 分鐘' in page.locator('#v742ActionMessage').inner_text()
 assert '最新回報 30 分鐘' in page.locator('#v742ActionMessage').inner_text()
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/restart').length")==1
 assert page.evaluate("Object.keys(calls.find(x=>x.url==='/api/vehicle/restart').body).sort().join(',')")=='confirmedParked,requestId'
 assert page.evaluate("calls.filter(x=>['/api/vehicle/start','/api/vehicle/stop'].includes(x.url)).length")==0
 page.wait_for_timeout(3500)
 assert page.locator('#v742ActionDialog').is_visible()
 page.locator('#v742ActionDialog').wait_for(state='hidden',timeout=2500)
 page.evaluate("document.getElementById('tab-climatecenter').click()")
 # A second confirmed OFF→ON may have the same remaining time; do not falsely claim extension.
 page.evaluate("""()=>{mockResponse.sameTimer=true;mockResponse.refreshFailed=true;mockResponse.status.observation.remainingMinutes=15;update()}""")
 page.wait_for_function("!document.getElementById('v743Restart').disabled")
 page.locator('#v743Restart').click()
 page.wait_for_function("document.getElementById('v742ActionMessage').textContent.includes('計時未確認延長')")
 assert '車端已確認重新啟動' in page.locator('#v742ActionMessage').inner_text()
 assert '最新回報 15 分鐘' in page.locator('#v742ActionMessage').inner_text()
 assert '車況讀取失敗' in page.locator('#v742ActionMessage').inner_text()
 assert page.locator('#v749RestartSteps li').nth(3).get_attribute('data-state')=='failed'
 page.locator('#v742ActionClose').click()
 page.wait_for_function("!document.getElementById('v743Restart').disabled")
 page.evaluate("mockResponse.restartUnknown=true")
 page.locator('#v743Restart').click()
 page.wait_for_function("document.getElementById('v742ActionMessage').textContent.includes('STOP 結果未確認，未送出 START')")
 assert page.locator('#v749ActionCountdown').is_hidden()
 page.wait_for_timeout(5200)
 assert page.locator('#v742ActionDialog').is_visible()
 assert not unexpected,unexpected
 assert page.evaluate("new Set(calls.filter(x=>x.url==='/api/vehicle/restart').map(x=>x.body.requestId)).size")==3
 assert page.evaluate("calls.filter(x=>['/api/vehicle/start','/api/vehicle/stop'].includes(x.url)).length")==0
 page.locator('#v742ActionClose').click()
 page.evaluate("status.recoveryRequired=true;render()")
 assert page.locator('#v743Restart').is_disabled() and page.locator('#v744RestartCockpit').is_disabled()
 page.evaluate("""()=>{mockResponse.status.recoveryRequired=false;mockResponse.status.observation.driveState='on';update()}""")
 page.wait_for_timeout(350)
 assert page.locator('#v743Restart').is_disabled() and page.locator('#v744RestartCockpit').is_disabled()
 page.evaluate("""()=>{mockResponse.status.observation.driveState='unknown';mockResponse.status.observation.capturedAt=new Date(Date.now()-190000).toISOString();update()}""")
 page.wait_for_timeout(350)
 assert page.locator('#v743Restart').is_disabled() and page.locator('#v744RestartCockpit').is_disabled()
 assert not errors,errors
 b.close()
 print('PASS V7.4.9: one click, shared labels, actual stage progress, full read result, 5s auto-close, failure retained, repeated request IDs, mobile widths and prior controls')
