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



 page.evaluate("""()=>{const orig=fetch;window.ops={};window.fetch=async(url,opts)=>{const post=opts?.method==='POST';const body=post?JSON.parse(opts.body):null;const st=mockResponse.status;if(url.startsWith('/api/operations/')&&ops[url.split('/').pop()])return {ok:true,json:async()=>structuredClone(ops[url.split('/').pop()])};if(post&&url==='/api/camper/start'){calls.push({url,body,method:'POST'});const op=ops[body.requestId]={id:body.requestId,command:'camper',state:'running'};st.busy=true;st.operationId=op.id;st.camper={active:true,phase:'preflight',cycles:0,sessionId:'session_'+op.id,remainingSeconds:body.totalMinutes*60,totalMinutes:body.totalMinutes,minBatteryPercent:body.minBatteryPercent};return {ok:true,json:async()=>structuredClone(op)};}if(post&&url==='/api/vehicle/stop'&&st.camper.active){calls.push({url,body,method:'POST'});ops[st.operationId].state='succeeded';const op=ops[body.requestId]={id:body.requestId,command:'stop',state:'succeeded'};st.busy=false;st.operationId=null;st.recoveryRequired=false;st.camper={active:false,phase:'idle',cycles:1,stopConfirmed:true,reason:'manual'};st.observation.state='off';st.observation.remainingMinutes=0;st.observation.capturedAt=new Date().toISOString();return {ok:true,json:async()=>structuredClone(op)};}return orig(url,opts);};} """)
 def model(js):
  page.evaluate(js+';update()');page.wait_for_timeout(250)
 model("mockResponse.status.driveMappingConfigured=false;mockResponse.status.observation.driveState='unknown';mockResponse.status.observation.driveAt=null")
 page.locator('#vcCampCard').click()
 assert page.locator('#v751CampModal').is_visible() and page.locator('#vehicle').is_visible() and page.locator('#camper').is_hidden()
 assert page.locator('#v751CampEnable').is_disabled()
 page.locator('#v751Parked').check();assert page.locator('#v751CampEnable').is_enabled()
 for width in [1536,390,320]:
  page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(100)
  assert page.locator('#v751CampModal').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),width
 page.set_viewport_size({'width':1536,'height':1000})
 if os.getenv('V751_PREVIEW'):page.locator('#v751CampModal').screenshot(path=os.environ['V751_PREVIEW'])
 page.locator('#v751Hours').fill('3');page.locator('#v751Threshold').fill('35');page.locator('#v751CampEnable').click()
 page.wait_for_function("status.camper.active&&status.camper.phase==='preflight'")
 assert page.locator('#v751CampProgress').is_visible() and '啟用中' in page.locator('#v751CampBadge').inner_text()
 assert page.evaluate('operation===null')
 assert len(page.evaluate("calls.filter(x=>x.method==='POST')"))==1
 body=page.evaluate("calls.find(x=>x.url==='/api/camper/start').body")
 assert body['startClimateIfOff'] and body['confirmedParked'] and body['totalMinutes']==180 and body['minBatteryPercent']==35
 model("mockResponse.status.camper.phase='wait_start'")
 assert '等待車端 ON' in page.locator('#v751CampStage').inner_text()
 model("mockResponse.status.camper.phase='running';mockResponse.status.camper.cycles=1;mockResponse.status.observation.state='on';mockResponse.status.observation.remainingMinutes=30;mockResponse.status.observation.capturedAt=new Date().toISOString()")
 assert page.locator('#v751CampState').inner_text()=='啟用成功'
 assert page.locator('#v751CampBadge').inner_text()=='露營模式啟動'
 page.wait_for_function("!document.getElementById('v751CampModal').open",timeout=7000)
 assert page.locator('#v706ClimateStop').is_enabled() and page.locator('#v706Climate').is_hidden()
 # Active camper owns the recovery flag but may accept one manual action at a time.
 model("mockResponse.status.camperActionsAvailable=true;mockResponse.status.recoveryRequired=true;mockResponse.status.camper.remainingSeconds=10700;mockResponse.status.camper.roundRemainingSeconds=1200")
 assert page.locator('#v744RestartCockpit').is_enabled() and page.locator('#v70Read').is_enabled()
 assert page.locator('#v743Restart').is_enabled() and page.locator('#campReadStatus').is_enabled()
 page.evaluate("""()=>{const previous=fetch;window.fetch=async(url,opts)=>{const post=opts?.method==='POST',body=post?JSON.parse(opts.body):null,st=mockResponse.status;if(post&&st.camper.active&&['/api/vehicle/restart','/api/vehicle/read'].includes(url)){calls.push({url,body,method:'POST'});const cmd=url.split('/').pop();const op=ops[body.requestId]={id:body.requestId,command:cmd,state:'running',createdAt:new Date().toISOString()};window.campSubId=body.requestId;window.campSessionOp=st.operationId;st.operationId=op.id;st.camperActionsAvailable=false;st.camper.phase=cmd==='read'?'camper_manual_read':'camper_renew_stop';if(cmd==='restart'){st.restartView={operationId:op.id,beforeMinutes:20,stage:'stopping'};st.climateCommand={command:'stop',cloudState:'successful'};}return {ok:true,json:async()=>structuredClone(op)};}return previous(url,opts);};}""")
 session=page.evaluate('status.camper.sessionId')
 for i in range(2):
  page.locator('#v744RestartCockpit').click();page.wait_for_function("status.camper.phase==='camper_renew_stop'")
  assert page.locator('#v742ActionDialog').is_visible() and page.locator('#v744RestartCockpit').is_disabled() and page.locator('#v70Read').is_disabled()
  model("mockResponse.status.camper.phase='camper_renew_start';mockResponse.status.restartView.stage='starting';mockResponse.status.observation.state='off'")
  assert page.locator('#v744RestartCockpit').is_hidden()
  model("ops[campSubId].state='succeeded';ops[campSubId].result='restart_confirmed';mockResponse.status.restartView.stage='confirmed';mockResponse.status.restartView.afterMinutes=30;mockResponse.status.restartView.timerExtended=true;mockResponse.status.climateCommand={command:'restart',cloudState:'successful',refreshState:'saved'};mockResponse.status.observation.state='on';mockResponse.status.observation.remainingMinutes=30;mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.camper.cycles++;mockResponse.status.camper.remainingSeconds-=10;mockResponse.status.camper.roundRemainingSeconds=1800;mockResponse.status.camper.phase='running';mockResponse.status.operationId=campSessionOp;mockResponse.status.camperActionsAvailable=true")
  page.wait_for_function("!operation&&document.getElementById('v742ActionMessage').textContent.includes('執行成功')")
  page.wait_for_function("!document.getElementById('v742ActionDialog').open",timeout=7000)
  assert page.locator('#v744RestartCockpit').is_enabled() and page.locator('#v751CampBadge').is_visible()
  assert page.evaluate('status.camper.sessionId')==session
 # Read while camping uses the normal read endpoint and progress dialog.
 page.locator('#v70Read').click();page.wait_for_function("status.camper.phase==='camper_manual_read'")
 assert page.locator('#readProgress').is_visible() and page.locator('#v744RestartCockpit').is_disabled()
 model("ops[campSubId].state='succeeded';mockResponse.snapshot.savedAt=new Date().toISOString();mockResponse.status.camper.phase='running';mockResponse.status.operationId=campSessionOp;mockResponse.status.camperActionsAvailable=true")
 page.wait_for_function("readTerminal()",timeout=10000)
 if page.locator('#readProgress').is_visible():page.locator('#readProgressDone').click()
 assert page.evaluate('status.camper.active&&status.camper.sessionId')==session
 assert page.locator('#v744RestartCockpit').is_enabled() and page.locator('#v70Read').is_enabled()
 model("mockResponse.status.camperActionsAvailable=false")
 assert page.locator('#v744RestartCockpit').is_disabled() and page.locator('#v70Read').is_disabled()
 # During a renewal OFF transition, stop remains available and START stays hidden.
 model("mockResponse.status.camper.phase='camper_renew_start';mockResponse.status.observation.state='off'")
 assert page.locator('#v706ClimateStop').is_visible() and page.locator('#v706ClimateStop').is_enabled() and page.locator('#v706Climate').is_hidden()
 page.locator('#v706ClimateStop').click();assert page.locator('#climateConfirmModal').is_visible()
 page.locator('#climateConfirmSubmit').click();page.wait_for_function("!status.camper.active&&!operation&&!manualClimatePending")
 assert page.locator('#v751CampBadge').is_hidden() and page.locator('#v706Climate').is_visible()
 assert [x['url'] for x in page.evaluate("calls.filter(x=>x.method==='POST')")]==['/api/camper/start','/api/vehicle/restart','/api/vehicle/restart','/api/vehicle/read','/api/vehicle/stop']
 page.wait_for_function("!document.getElementById('v727ClimateProgress').open",timeout=6000)
 # Already ON: same one-start endpoint; failure must remain visible and not replay.
 model("mockResponse.status.observation.state='on';mockResponse.status.observation.remainingMinutes=20;mockResponse.status.observation.capturedAt=new Date().toISOString()")
 page.locator('#vcCampCard').click();page.locator('#v751Parked').check();page.locator('#v751CampEnable').click()
 page.wait_for_function("status.camper.active&&status.camper.phase==='preflight'")
 model("ops[mockResponse.status.operationId].state='failed';ops[mockResponse.status.operationId].error='battery';mockResponse.status.camper.active=false;mockResponse.status.busy=false;mockResponse.status.operationId=null")
 page.wait_for_function("document.getElementById('v751CampState').textContent==='露營未確認啟用'")
 assert page.locator('#v751CampModal').is_visible();assert '電量' in page.locator('#v751CampStage').inner_text()
 page.locator('#v751CampDone').click()
 model("mockResponse.status.observation.driveState='on';mockResponse.status.observation.driveAt=new Date().toISOString()")
 page.locator('#vcCampCard').click();page.locator('#v751Parked').check();assert page.locator('#v751CampEnable').is_disabled()
 assert not errors,errors
 b.close();print('PASS V7.5.2 camp active repeated restart, read, modal, linked stop, failure, mobile')
