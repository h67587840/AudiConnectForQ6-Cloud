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
 for name in ['theme.js','cockpit.js','app.js','carousel.js','tabs.js','trips.js','diagnostics.js','insights.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js','dashboard-v764.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('function maybeAutoRead(){','function maybeAutoRead(){return;') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()")



 def set_state(state='off', age=0, busy=False, camp=False, drive='off', controls=True, recovery=False):
  page.evaluate("""async ([state,age,busy,camp,drive,controls,recovery])=>{const t=new Date(Date.now()-age).toISOString();Object.assign(mockResponse.status,{busy,controlsEnabled:controls,recoveryRequired:recovery,camperActionsAvailable:camp});Object.assign(mockResponse.status.observation,{state,capturedAt:t,remainingMinutes:state==='on'?20:0,driveState:drive,driveAt:new Date().toISOString()});mockResponse.status.camper={active:camp,phase:camp?'running':'idle',cycles:camp?1:0,remainingSeconds:6000,totalMinutes:120,minBatteryPercent:30};await update()}""",[state,age,busy,camp,drive,controls,recovery])
 def verify(start,stop,restart,tone,animation):
  for id,show in [('v706Climate',start),('v706ClimateStop',stop),('v744RestartCockpit',restart),('v706CockpitClimate',True)]:
   assert page.locator('#'+id).is_visible()==show,(id,show)
  assert page.locator('#v719ClimateStateIcon').get_attribute('data-icon')==({'on':'fan','off':'power','unknown':'unknown','stale':'fan'}[tone])
  assert page.locator('#v719ClimateStateIcon').get_attribute('data-tone')==tone
  assert page.locator('#v719ClimateStateIcon svg[data-kind=fan]').evaluate('e=>getComputedStyle(e).animationName')==animation
  assert page.locator('#v719ClimateStateIcon svg[data-kind='+({'on':'fan','off':'power','unknown':'unknown','stale':'fan'}[tone])+']').is_visible()
 for width in [1536,1040,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  set_state();verify(True,False,False,'off','none');assert not page.locator('#v706Climate').is_disabled()
  set_state('on');verify(False,True,True,'on','v719-fan');assert not page.locator('#v706ClimateStop').is_disabled() and not page.locator('#v744RestartCockpit').is_disabled()
  assert page.locator('#v706CockpitClimate .v724-climate-pair').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),width
  assert page.locator('#v774CockpitClimateSettings').count()==0
  print('PASS OFF/ON, original icons, controls, width',width,flush=True)
 page.set_viewport_size({'width':1536,'height':1000})
 assert page.locator('#v712ApplyCockpit').is_hidden()
 assert page.locator('#v706Minus').is_visible() and page.locator('#v706Plus').is_visible()
 set_state('unknown');verify(True,False,False,'unknown','none')
 set_state('on',age=190000);verify(False,True,True,'stale','none');assert page.locator('#v744RestartCockpit').is_disabled()
 set_state('off',drive='on');assert page.locator('#v706Climate').is_disabled()
 set_state('off',busy=True);assert page.locator('#v706Climate').is_disabled()
 set_state('off',controls=False);assert page.locator('#v706Climate').is_disabled()
 set_state('off',recovery=True);assert page.locator('#v706ClimateStop').is_visible()
 set_state('on',camp=True);verify(False,True,True,'on','v719-fan');assert page.locator('#v751CampBadge').is_visible()
 page.locator('#v706ClimateStop').click();assert page.locator('#climateConfirmModal').is_visible();page.locator('#climateConfirmCancel').click();assert not page.evaluate("calls.some(x=>x.url==='/api/vehicle/stop')")
 set_state('off');page.locator('#v706CockpitClimate .v706-climate-heading').click();assert page.locator('#climatecenter').is_visible();assert page.locator('#v732Send').count()==1
 page.evaluate("document.getElementById('tab-vehicle').click()")
 page.locator('#v706Climate').click();page.wait_for_function("mockOp?.command==='start'&&document.getElementById('v727ClimateProgress').open")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start').length")==1
 page.evaluate("""async()=>{mockResponse.status.observation.state='on';mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.observation.remainingMinutes=30;mockResponse.status.busy=false;mockResponse.status.operationId=null;mockResponse.status.climateCommand={command:'start',result:'vehicle_confirmed',cloudState:'successful',refreshState:'saved'};mockResponse.status.temperatureCommand=null;mockOp.state='succeeded';await update()}""")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'")
 page.locator('#v727ProgressClose').click();page.wait_for_function("!document.getElementById('v706ClimateStop').disabled")
 verify(False,True,True,'on','v719-fan')
 if os.getenv('V775_PREVIEW'):page.locator('#v706CockpitClimate').screenshot(path=os.environ['V775_PREVIEW'],animations='allow')
 page.locator('#v706ClimateStop').click();page.wait_for_function("mockOp?.command==='stop'")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/stop').length")==1
 page.evaluate("""async()=>{mockResponse.status.observation.state='off';mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.observation.remainingMinutes=0;mockResponse.status.busy=false;mockResponse.status.operationId=null;mockResponse.status.climateCommand={command:'stop',result:'vehicle_confirmed',cloudState:'successful',refreshState:'saved'};mockOp.state='succeeded';await update()}""")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'");page.locator('#v727ProgressClose').click();verify(True,False,False,'off','none')
 assert not errors,errors
 b.close();print('PASS V7.7.5 mock start/stop, safety conditions, stale/unknown, camping confirmation and settings navigation')
