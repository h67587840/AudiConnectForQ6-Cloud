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
 for width in [1536,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  set_state('off');assert page.locator('#scCamp').inner_text()=='待機'
  set_state('on');assert page.locator('#scCamp').inner_text()=='待機'
  assert page.locator('#v716ClimateRemaining').inner_text() not in ('—','00:00')
  set_state('on',camp=True);assert page.locator('#scCamp').inner_text()=='露營模式運作中'
  assert page.locator('#vcCampCard').get_attribute('data-state')=='active'
  assert page.locator('#vcCampCard').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),width
  assert page.locator('#scCamp').evaluate("e=>getComputedStyle(e,'::before').animationName")=='v784-camp-pulse'
  assert page.locator('#scCampEstimate,#v736CampClock,#scCampDetail').count()==0
 for phase in ['renewing','camper_renew_stop','camper_renew_start','wait_refresh','wait_start','camper_manual_restart']:
  page.evaluate('async p=>{mockResponse.status.camper.phase=p;await update()}',phase)
  assert page.locator('#scCamp').inner_text()=='空調接續中',phase
  assert page.locator('#vcCampCard').get_attribute('data-state')=='pending',phase
  page.wait_for_function("document.getElementById('v764ClimateCamp').textContent.includes('空調接續中')")
 for phase,label in [('preflight','露營準備中'),('camper_initial_wake','喚醒車輛中'),('stopping','停止中'),('wait_final_stop','等待關閉確認')]:
  page.evaluate('async p=>{mockResponse.status.camper.phase=p;mockResponse.status.camper.cycles=0;await update()}',phase)
  assert page.locator('#scCamp').inner_text()==label,phase
 set_state('on',camp=True)
 page.emulate_media(reduced_motion='reduce')
 assert page.locator('#scCamp').evaluate("e=>getComputedStyle(e,'::before').animationName")=='none'
 page.emulate_media(reduced_motion='no-preference')
 page.evaluate("async()=>{mockResponse.status.camper.nextCheckAt=new Date(Date.now()+600000).toISOString();mockResponse.status.camper.roundRemainingSeconds=900;await update()}")
 before=page.locator('#v3CampTime').text_content();assert before!='—'
 page.wait_for_function("initial=>document.getElementById('v3CampTime').textContent!==initial",arg=before,timeout=6000)
 assert page.locator('#next').text_content()!='—' and page.locator('#roundRemaining').text_content()!='—'
 assert page.locator('#cycles').text_content()=='1'
 page.locator('#vcCampCard').click();assert page.locator('#v751CampModal').is_visible();page.locator('#v751CampDetails').click();assert page.locator('#camper').is_visible()
 page.evaluate("document.getElementById('tab-vehicle').click()")
 page.evaluate("async()=>{window.mockCampEnd=Date.now()-1000;await update()}")
 assert page.locator('#vcCampCard').get_attribute('data-state')=='pending'
 assert '待確認' in page.locator('#scCamp').inner_text()
 page.evaluate("async()=>{mockResponse.status.camper.active=false;mockResponse.status.camper.phase='error';await update()}")
 assert page.locator('#vcCampCard').get_attribute('data-state')=='error'
 assert page.locator('#scCamp').inner_text()=='操作異常'
 page.evaluate("async()=>{mockResponse.auth.hasTokens=false;await update()}")
 assert page.locator('#vcCampCard').get_attribute('data-state')=='unknown'
 assert page.locator('#scCamp').text_content()=='狀態待確認'
 assert not page.evaluate("calls.some(x=>x.method==='POST'&&!['/api/vehicle/read','/api/vehicle/identity'].includes(x.url))")
 assert not errors,errors
 b.close()
print('PASS V7.8.4 status-only homepage, responsive, renewal, uncertainty, reduced motion, details and no control requests')
