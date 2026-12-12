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




 def mode(value, age=0, active=True, cycles=1):
  page.evaluate("""([value,age,active,cycles])=>{mockResponse.snapshot.fields=[{id:'climate_mode',group:'climate',display:value,quality:'ok',capturedAt:new Date(Date.now()-age).toISOString()}];mockResponse.status.observation.state=active?'on':'off';mockResponse.status.observation.remainingMinutes=active?20:0;mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.camper={active,phase:active?'running':'idle',cycles,remainingSeconds:6000,totalMinutes:120,minBatteryPercent:30};update()}""",[value,age,active,cycles])
  page.wait_for_timeout(250)
 head=page.locator('#v706CockpitClimate .v718-climate-heading')
 for width in [1920,1536,1280,1024,768,540,390,320]:
  page.set_viewport_size({'width':width,'height':1000});page.wait_for_timeout(80)
  for value,age,cycles in [('Comfort',0,1),('Economy',0,1),('Comfort',1900000,1),('Comfort',0,0)]:
   mode(value,age,True,cycles)
   assert page.locator('#v751CampBadge').is_visible()
   data=head.evaluate("""e=>{const b=e.getBoundingClientRect();return {width:b.width,overflow:e.scrollWidth-e.clientWidth,children:[...e.children].map(c=>{const r=c.getBoundingClientRect();return {x:r.x,right:r.right,y:r.y+r.height/2}})}}""")
   ch=data['children']; assert len(ch)==4,data
   assert max(c['y'] for c in ch)-min(c['y'] for c in ch)<2,(width,value,data)
   assert all(ch[i]['right']<=ch[i+1]['x']+1 for i in range(3)),(width,value,data)
   assert data['overflow']<=1,(width,value,data)
  print('PASS header width',width, 'card inner',data['width'],flush=True)
 page.set_viewport_size({'width':1536,'height':1000});mode('Comfort')
 if os.getenv('V754_PREVIEW'):head.screenshot(path=os.environ['V754_PREVIEW'])
 mode('Comfort',active=False,cycles=0)
 assert page.locator('#v751CampBadge').is_hidden()
 assert page.locator('#v737ClimateModeBadge').is_visible()
 head.click();assert page.locator('#climatecenter').is_visible()
 assert not errors,errors
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 b.close();print('PASS V7.5.4 climate header layout and navigation')
