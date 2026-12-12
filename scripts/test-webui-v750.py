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


 def model(soc=55,target=80,charging='充電中',kind='交流 AC',targetAge=0,chargeAge=0,socAge=0):
  page.evaluate("""([soc,target,charging,kind,targetAge,chargeAge,socAge])=>{const t=age=>new Date(Date.now()-age).toISOString();const f=(id,display,number,age=0)=>({id,group:'energy',display,number,capturedAt:t(age),quality:'ok'});mockResponse.status.observation.battery=soc;mockResponse.status.observation.batteryAt=t(socAge);mockResponse.snapshot.fields=[f('charging',charging,null,chargeAge),f('charge_type',kind,null),f('charge_power','6.7 kW',6.7),f('charge_remaining','395 分鐘',395),...(target===null?[]:[f('target_soc',target+'%',target,targetAge)])];update()}""",[soc,target,charging,kind,targetAge,chargeAge,socAge]);page.wait_for_timeout(250)
 model()
 assert page.locator('#vcBatteryTitle').inner_text()=='高壓電池充電'
 assert page.locator('#vcBattery').inner_text()=='55%'
 assert page.locator('#vcBatteryTargetLegend').inner_text()=='目標 80%'
 assert page.locator('#vcBatteryCard').get_attribute('data-target-segment')=='true'
 assert page.locator('#vcBatteryArc').get_attribute('stroke-dasharray')=='55 100'
 assert page.locator('#vcBatteryTargetArc').get_attribute('visibility')=='visible'
 assert page.locator('#vcBatteryTargetArc').evaluate('e=>getComputedStyle(e).stroke')=='rgb(39, 215, 237)'
 assert page.locator('#vcBatteryFlow').evaluate('e=>getComputedStyle(e).animationName')=='v750-flow'
 assert page.locator('#vcBatteryTargetArc').evaluate('e=>Math.abs(e.getTotalLength()/document.getElementById("vcBatteryArc").getTotalLength()-.25)<.005')
 assert page.locator('#vcChargeType').inner_text()=='AC'
 assert page.locator('#vcChargingPower').inner_text()=='6.7 kW'
 if os.getenv('V750_PREVIEW'):page.locator('#vcBatteryCard').screenshot(path=os.environ['V750_PREVIEW'])
 for width in [1536,768,390,320]:
  page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(100)
  assert page.locator('#vcBatteryCard').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),width
  assert page.locator('#vcBatteryLegend').is_visible()
 page.emulate_media(reduced_motion='reduce');assert page.locator('#vcBatteryFlow').evaluate('e=>getComputedStyle(e).animationName')=='none';page.emulate_media(reduced_motion='no-preference')
 model(soc=60,target=100,kind='直流 DC');assert page.locator('#vcChargeType').inner_text()=='DC' and page.locator('#vcBattery').inner_text()=='60%'
 model(soc=80,target=80);assert page.locator('#vcBatteryTargetArc').get_attribute('visibility')=='hidden'
 model(soc=90,target=80);assert page.locator('#vcBatteryCard').get_attribute('data-target-segment')=='false'
 model(target=None);assert page.locator('#vcBatteryTargetLegend').inner_text()=='目標未回報' and page.locator('#vcBatteryArc').evaluate('e=>getComputedStyle(e).animationName')=='v750-current-breathe'
 model(targetAge=1900000);assert page.locator('#vcBatteryTargetLegend').inner_text()=='上次目標 80%' and page.locator('#vcBatteryTargetArc').get_attribute('visibility')=='hidden'
 model(socAge=1900000);assert page.locator('#vcBatteryCard').get_attribute('data-target-segment')=='false'
 model(charging='未充電');assert page.locator('#vcBatteryTitle').inner_text()=='高壓電池' and page.locator('#vcBatteryLegend').is_hidden() and page.locator('#vcChargingInfo').is_hidden() and page.locator('#vcBatteryFlow').evaluate('e=>getComputedStyle(e).animationName')=='none'
 model(chargeAge=1900000);assert page.locator('#vcBatteryCard').get_attribute('data-charging')=='false'
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 assert not errors,errors
 b.close();print('PASS V7.5.0: dual arc exact geometry, CSS motion, AC/DC, unknown/stale target, target<=SOC, stop, reduced motion, mobile, no control POST')
