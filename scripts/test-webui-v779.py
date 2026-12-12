"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,accessPinConfigured=True,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False,displayName="example@example.test"),snapshot=dict(savedAt=now,complete=True,fields=[dict(id='climate_target',group='climate',label='設定溫度',display='24°C',quality='ok',capturedAt=now,number=24),dict(id='climate_mode',group='climate',label='空調模式',display='舒適',quality='ok',capturedAt=now,number=None)]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':1000},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);f=root/u.path.lstrip('/')
  if u.hostname=='local.test' and f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css','dashboard-v764.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/account/logout'){mockResponse.auth.hasTokens=false;return {ok:true,json:async()=>({loggedOut:true})};}if(url==='/api/status'){if(mockResponse.status.camper.active&&window.mockCampEnd)mockResponse.status.camper.remainingSeconds=Math.max(0,Math.ceil((window.mockCampEnd-Date.now())/1000));return {ok:true,json:async()=>structuredClone(mockResponse)};}if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(['/api/vehicle/start','/api/vehicle/stop','/api/vehicle/temperature'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;mockResponse.status.climateCommand={command:action,result:'submitting',cloudState:'not_checked'};if(action==='start'||action==='temperature')mockResponse.status.temperatureCommand={result:'reading',targetC:body.targetTemperatureC,operationId:mockOp.id};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','carousel.js','tabs.js','trips.js','diagnostics.js','insights.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js','dashboard-v764.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('function maybeAutoRead(){','function maybeAutoRead(){return;') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()")



 def set_state(state='off', age=0, busy=False, camp=False, drive='off', controls=True, recovery=False):
  page.evaluate("""async ([state,age,busy,camp,drive,controls,recovery])=>{const t=new Date(Date.now()-age).toISOString();Object.assign(mockResponse.status,{busy,controlsEnabled:controls,recoveryRequired:recovery,camperActionsAvailable:camp});Object.assign(mockResponse.status.observation,{state,capturedAt:t,remainingMinutes:state==='on'?20:0,driveState:drive,driveAt:new Date().toISOString()});window.mockCampEnd=camp?Date.now()+6000000:null;mockResponse.status.camper={active:camp,phase:camp?'running':'idle',cycles:camp?1:0,remainingSeconds:6000,totalMinutes:120,minBatteryPercent:30};await update()}""",[state,age,busy,camp,drive,controls,recovery])
 def verify(start,stop,restart,tone,animation):
  for id,show in [('v706Climate',start),('v706ClimateStop',stop),('v744RestartCockpit',False),('v776CockpitSettings',start),('v706CockpitClimate',True)]:
   assert page.locator('#'+id).is_visible()==show,(id,show)
  assert page.locator('#v719ClimateStateIcon').get_attribute('data-icon')=='fan'
  assert page.locator('#v719ClimateStateIcon').get_attribute('data-tone')==tone
  assert page.locator('#v719ClimateStateIcon svg[data-kind=fan]').evaluate('e=>getComputedStyle(e).animationName')==animation
  assert page.locator('#v719ClimateStateIcon svg[data-kind='+'fan'+']').is_visible()
 for width in [1536,1040,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  set_state();verify(True,False,False,'off','none');assert not page.locator('#v706Climate').is_disabled()
  set_state('on');verify(False,True,True,'on','v719-fan');assert not page.locator('#v706ClimateStop').is_disabled() and page.locator('#v744RestartCockpit').is_disabled()
  assert page.locator('#v706CockpitClimate .v724-climate-pair').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),width
  assert page.locator('#v776CockpitSettings').count()==1
  assert page.locator('#v776CockpitSettings span').inner_text()=='傳送設定'
  assert page.locator('#v776CockpitSettings').get_attribute('aria-label')=='傳送設定'
  assert page.locator('#v776CockpitSettings').get_attribute('title').startswith('傳送設定')
  assert page.locator('#vcBatteryCard').evaluate("e=>getComputedStyle(e).backdropFilter")==('blur(5px)' if width<=720 else 'blur(10px)')
  assert page.locator('#v706Minus').is_disabled() and page.locator('#v706Temp').is_disabled()
  print('PASS OFF/ON, fixed fan, controls, width',width,flush=True)
 page.set_viewport_size({'width':1536,'height':1000})
 set_state('off')
 for theme in ['white','dark','cockpit','racing']:
  page.evaluate("theme=>document.documentElement.dataset.theme=theme",theme)
  assert page.locator('#vcBatteryCard').evaluate("e=>getComputedStyle(e).backdropFilter")=='none',theme
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.screenshot(path=os.getenv('V779_SCREENSHOT','/tmp/v779.png'),full_page=True,animations='disabled')
 assert page.locator('#v712ApplyCockpit').is_hidden()
 assert page.locator('#v706Minus').is_visible() and page.locator('#v706Plus').is_visible()
 set_state('unknown');verify(True,False,False,'unknown','none');assert page.locator('#v706Climate').is_disabled() and page.locator('#v776CockpitSettings').is_disabled()
 set_state('on',age=190000);verify(False,True,True,'stale','none');assert page.locator('#v744RestartCockpit').is_disabled()
 set_state('off',drive='on');assert page.locator('#v706Climate').is_disabled()
 set_state('off',busy=True);assert page.locator('#v706Climate').is_disabled() and page.locator('#v776CockpitSettings').is_disabled() and page.locator('#v70Temp').is_disabled()
 set_state('off',controls=False);assert page.locator('#v706Climate').is_disabled()
 set_state('off',recovery=True);verify(True,False,False,'off','none');assert page.locator('#climateRecoveryStop').get_attribute('hidden') is None
 page.evaluate("mockResponse.status.climateCommand={result:'vehicle_unconfirmed'}");set_state('off');verify(True,False,False,'off','none');page.evaluate("mockResponse.status.climateCommand=null")
 set_state('on',camp=True);verify(False,True,True,'on','v719-fan');assert page.locator('#v751CampBadge').is_visible()
 assert page.locator('#scCampEstimate').count()==0;assert page.locator('#scCamp').inner_text()=='露營模式運作中';clock=page.locator('#v3CampTime').text_content();assert clock!='—';page.wait_for_function("initial=>document.getElementById('v3CampTime').textContent!==initial",arg=clock,timeout=5000)
 page.locator('#v706ClimateStop').click();assert page.locator('#climateConfirmModal').is_visible();page.locator('#climateConfirmCancel').click();assert not page.evaluate("calls.some(x=>x.url==='/api/vehicle/stop')")
 set_state('off');page.locator('#v706CockpitClimate .v706-climate-heading').click();assert page.locator('#climatecenter').is_visible();assert page.locator('#v732Send').is_visible()
 assert not page.locator('#v732Send').is_disabled()
 assert '設定空調' in page.locator('#v732Send').get_attribute('title')
 set_state('off',busy=True);assert page.locator('#v70Climate').is_visible() and page.locator('#v732Send').is_visible() and page.locator('#v70ClimateStop').is_hidden();assert page.locator('#v70Climate').is_disabled() and page.locator('#v732Send').is_disabled()
 set_state('off',recovery=True);assert page.locator('#v70ClimateStop').is_hidden() and page.locator('#climateRecoveryStop').is_visible()
 set_state('off');assert page.locator('#climateRecoveryStop').is_hidden()
 assert page.locator('#v70Climate').is_visible() and page.locator('#v70ClimateStop').is_hidden()
 set_state('on');assert page.locator('#v732Send').is_hidden() and page.locator('#v70Climate').is_hidden() and page.locator('#v70ClimateStop').is_visible() and page.locator('#v743Restart').is_hidden()
 assert page.locator('#v70Temp').is_disabled() and page.locator('#v732Comfort').is_disabled()
 set_state('off')
 page.evaluate("document.getElementById('tab-vehicle').click()")
 page.locator('#v706Climate').click();page.wait_for_function("mockOp?.command==='start'&&document.getElementById('v727ClimateProgress').open")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start').length")==1
 assert page.locator('#v776CockpitSettings').is_disabled() and page.locator('#v732Send').is_disabled() and page.locator('#v706Temp').is_disabled()
 page.evaluate("""async()=>{mockResponse.status.observation.state='on';mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.observation.remainingMinutes=30;mockResponse.status.busy=false;mockResponse.status.operationId=null;mockResponse.status.climateCommand={command:'start',result:'vehicle_confirmed',cloudState:'successful',refreshState:'saved'};mockResponse.status.temperatureCommand=null;mockOp.state='succeeded';await update()}""")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'")
 page.locator('#v727ProgressClose').click();page.wait_for_function("!document.getElementById('v706ClimateStop').disabled")
 verify(False,True,True,'on','v719-fan')
 assert page.locator('#scCampEstimate').count()==0 and page.locator('#scCamp').inner_text()=='待機'
 clock=page.locator('#v716ClimateRemaining').inner_text();page.wait_for_function("initial=>document.getElementById('v716ClimateRemaining').textContent!==initial",arg=clock,timeout=5000)
 if os.getenv('V776_PREVIEW'):page.locator('#v706CockpitClimate').screenshot(path=os.environ['V776_PREVIEW'],animations='allow')
 page.locator('#v706ClimateStop').click();page.wait_for_function("mockOp?.command==='stop'")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/stop').length")==1
 page.evaluate("""async()=>{mockResponse.status.observation.state='off';mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.observation.remainingMinutes=0;mockResponse.status.busy=false;mockResponse.status.operationId=null;mockResponse.status.climateCommand={command:'stop',result:'vehicle_confirmed',cloudState:'successful',refreshState:'saved'};mockOp.state='succeeded';await update()}""")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'");page.locator('#v727ProgressClose').click();verify(True,False,False,'off','none')
 # Drive the same actual mocked API flow from the center, not only by injecting state.
 page.locator('#v706CockpitClimate .v706-climate-heading').click();assert page.locator('#climatecenter').is_visible()
 assert page.locator('#v70Climate').is_visible() and page.locator('#v732Send').is_visible() and page.locator('#v70ClimateStop').is_hidden()
 page.locator('#v70Climate').click();page.wait_for_function("mockOp?.command==='start'&&document.getElementById('v727ClimateProgress').open")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start').length")==2
 assert page.locator('#v70Climate').is_disabled() and page.locator('#v732Send').is_disabled() and page.locator('#v776CockpitSettings').is_disabled()
 # Even a direct scripted attempt must be rejected by the settings handler.
 page.evaluate("document.getElementById('v732Send').onclick()")
 assert not page.evaluate("calls.some(x=>x.url==='/api/vehicle/temperature'||x.url==='/api/vehicle/climate-settings')")
 page.evaluate("""async()=>{mockResponse.status.observation.state='on';mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.observation.remainingMinutes=30;mockResponse.status.busy=false;mockResponse.status.operationId=null;mockResponse.status.climateCommand={command:'start',result:'vehicle_confirmed',cloudState:'successful',refreshState:'saved'};mockResponse.status.temperatureCommand=null;mockOp.state='succeeded';await update()}""")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'");page.locator('#v727ProgressClose').click();page.wait_for_function("!document.getElementById('v70ClimateStop').disabled")
 assert page.locator('#v70Climate').is_hidden() and page.locator('#v732Send').is_hidden() and page.locator('#v70ClimateStop').is_visible()
 page.locator('#v70ClimateStop').click();page.wait_for_function("mockOp?.command==='stop'")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/stop').length")==2
 page.evaluate("""async()=>{mockResponse.status.observation.state='off';mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.observation.remainingMinutes=0;mockResponse.status.busy=false;mockResponse.status.operationId=null;mockResponse.status.climateCommand={command:'stop',result:'vehicle_confirmed',cloudState:'successful',refreshState:'saved'};mockOp.state='succeeded';await update()}""")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'");page.locator('#v727ProgressClose').click();assert page.locator('#v70Climate').is_visible() and page.locator('#v732Send').is_visible() and page.locator('#v70ClimateStop').is_hidden()
 print('PASS center actual mocked start/stop and settings lock',flush=True)
 # OFF during camper renewal: normal START/settings stay disabled; camper stop survives.
 set_state('off',camp=True);assert page.locator('#v70Climate').is_visible() and page.locator('#v732Send').is_visible() and page.locator('#v70ClimateStop').is_hidden();assert page.locator('#v70Climate').is_disabled() and page.locator('#v732Send').is_disabled();assert not page.locator('#camperStop').is_disabled()
 set_state('off')
 page.evaluate("document.getElementById('tab-vehicle').click()")
 page.locator('#v706Plus').click()
 expected=page.evaluate('window.selectedClimateTarget()')
 page.locator('#v776CockpitSettings').click();page.wait_for_function("mockOp?.command==='temperature'&&document.getElementById('v727ClimateProgress').open")
 assert page.locator('#vehicle').is_visible() and page.locator('#climatecenter').is_hidden()
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/temperature').length")==1
 assert page.evaluate("calls.find(x=>x.url==='/api/vehicle/temperature').body.targetTemperatureC")==expected
 for id in ['v727ProgressTarget','v727ProgressElapsed','v727ProgressEvidence','v727ProgressId']:
  assert page.locator('#'+id).is_hidden(),id
 assert page.locator('#v727ClimateProgress .read-progress-meta').is_hidden()
 assert page.locator('#v727ProgressTitle').inner_text()=='傳送空調設定'
 assert page.locator('#v776CockpitSettings').is_disabled() and page.locator('#v732Send').is_disabled()
 page.evaluate("document.getElementById('v776CockpitSettings').onclick();document.getElementById('v732Send').onclick()")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/temperature').length")==1
 page.evaluate("climateProgress.started=Date.now()-30001;renderClimateProgress()")
 assert page.locator('#v727ProgressState').inner_text()=='等待設定結果'
 assert page.locator('#v727ProgressIcon').get_attribute('data-state')=='pending'
 page.evaluate("""async()=>{mockResponse.status.temperatureCommand.result='unconfirmed';mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='outcome_unknown';mockOp.error='temperature_unconfirmed';await update()}""")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='unknown'")
 assert page.locator('#v727ProgressState').inner_text()=='設定結果尚未確認'
 assert page.locator('#v727ClimateProgress .read-progress-meta').is_hidden()
 page.locator('#v727ProgressClose').click()
 page.locator('#v706CockpitClimate .v706-climate-heading').click()
 page.locator('#v732Send').click();page.wait_for_function("mockOp?.command==='temperature'&&mockOp.state==='running'")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/temperature').length")==2
 page.evaluate("""async()=>{mockResponse.status.temperatureCommand.result='vehicle_confirmed';mockResponse.status.temperatureCommand.refreshState='saved';mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';await update()}""")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'")
 assert page.locator('#v727ClimateProgress .read-progress-meta').is_hidden()
 page.locator('#v727ClimateProgress').wait_for(state='hidden',timeout=6000)
 print('PASS direct cockpit and center settings, hidden technical data, timeout and no duplicate PUT, success auto-close',flush=True)
 assert not errors,errors
 b.close();print('PASS V7.7.9 glass and climate regression')
