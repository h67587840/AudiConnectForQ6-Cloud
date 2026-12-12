"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,driveMappingConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':1000},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);f=root/u.path.lstrip('/')
  if u.hostname=='local.test' and f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(['/api/vehicle/start','/api/vehicle/stop'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;mockResponse.status.climateCommand={command:action,result:'submitting',cloudState:'not_checked'};if(action==='start')mockResponse.status.temperatureCommand={result:'reading',targetC:body.targetTemperatureC};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('let autoReadReady=false','let autoReadReady=true') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()&&!document.getElementById('v706Climate').disabled")
 assert page.locator('#v712ApplyCockpit').is_hidden() and page.locator('#v712ApplyCenter').is_hidden()
 assert page.locator('#v706Climate').is_visible() and page.locator('#v706ClimateStop').is_hidden()

 page.evaluate("""()=>{const original=fetch;window.fetch=async(url,opts)=>{if(!url.startsWith('/api/camper/')||opts?.method!=='POST')return original(url,opts);const body=JSON.parse(opts.body);calls.push({url,body,method:'POST'});const start=url.endsWith('/start');mockOp={id:body.requestId,command:start?'camper':'camper_stop',state:start?'running':'succeeded'};mockResponse.status.busy=start;mockResponse.status.camper=start?{active:true,phase:'running',cycles:1,sessionId:'camp_test',remainingSeconds:7200,totalMinutes:body.totalMinutes,minBatteryPercent:body.minBatteryPercent}:{active:false,phase:'idle',cycles:1,stopConfirmed:true,reason:'manual'};return {ok:true,json:async()=>structuredClone(mockOp)};};}""")
 page.locator('#vcCampCard').click()
 assert page.locator('#camper').is_visible() and page.locator('#camperStart').is_visible()
 assert not page.locator('#camp52Settings').evaluate('e=>e.open')
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 def model(js):
  page.evaluate(js+';update()');page.wait_for_timeout(300)
 model("mockResponse.status.driveMappingConfigured=false;mockResponse.status.observation.driveState='unknown';mockResponse.status.observation.driveAt=null")
 assert page.locator('#camperStart').is_disabled() and 'DriveStatus' in page.locator('#campDriveHint').inner_text()
 assert page.locator('#vcQuickCamp').is_enabled() and page.locator('#campReadStatus').is_enabled()
 model("mockResponse.status.driveMappingConfigured=true;mockResponse.status.observation.driveState='on';mockResponse.status.observation.driveAt=new Date().toISOString()")
 assert page.locator('#camperStart').is_disabled() and '運作中' in page.locator('#campDriveHint').inner_text()
 model("mockResponse.status.observation.driveState='off';mockResponse.status.observation.driveAt=new Date(Date.now()-300000).toISOString()")
 assert page.locator('#camperStart').is_enabled() and page.locator('#camperStart').inner_text()=='檢查並啟動露營'
 # A missing DriveStatus no longer prevents adoption of recent, confirmed remote climate.
 model("mockResponse.status.driveMappingConfigured=false;mockResponse.status.observation.driveState='unknown';mockResponse.status.observation.driveAt=null;mockResponse.status.observation.state='on';mockResponse.status.observation.remainingMinutes=25;mockResponse.status.observation.capturedAt=new Date().toISOString()")
 assert page.locator('#camperStart').is_enabled() and page.locator('#camperStart').inner_text()=='啟用露營模式'
 assert '直接接管' in page.locator('#campDriveHint').inner_text()
 model("mockResponse.status.observation.capturedAt=new Date(Date.now()-181000).toISOString()")
 assert page.locator('#camperStart').is_disabled()
 model("mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.observation.driveState='on';mockResponse.status.observation.driveAt=new Date().toISOString()")
 assert page.locator('#camperStart').is_disabled()
 model("mockResponse.status.observation.driveState='unknown';mockResponse.status.observation.driveAt=null")
 assert page.locator('#camperStart').is_enabled()
 model("mockResponse.status.recoveryRequired=true")
 assert page.locator('#camperStart').is_disabled() and page.locator('#campRecoveryLink').is_visible()
 model("mockResponse.status.recoveryRequired=false")
 page.evaluate('window.confirm=()=>false');page.locator('#camperStart').click()
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 page.evaluate('window.confirm=()=>true');page.locator('#camperStart').click()
 page.wait_for_function("!document.getElementById('camperStop').disabled&&document.getElementById('camperStart').hidden")
 calls=page.evaluate("calls.filter(x=>x.method==='POST')")
 assert len(calls)==1 and calls[0]['url']=='/api/camper/start',calls
 assert calls[0]['body']['totalMinutes']==120 and calls[0]['body']['minBatteryPercent']==30 and calls[0]['body']['capacityKwh']==94.9 and calls[0]['body']['powerKw']==1.2 and calls[0]['body']['confirmedParked'] is True,calls
 # Renewal phase reflects server state; UI must never submit independent STOP/START.
 for phase,label in [('camper_renew_stop','等待車端 OFF'),('camper_renew_start','等待車端 ON')]:
  model(f"mockResponse.status.camper.phase='{phase}';mockResponse.status.camper.stopConfirmed=true")
  assert label in page.locator('#phase').inner_text()
  assert page.locator('#finalOff').inner_text()=='露營執行中'
  assert page.locator('#camperStop').is_enabled()
  assert len(page.evaluate("calls.filter(x=>x.method==='POST')"))==1
 page.locator('#camperStop').click();page.wait_for_function("!document.getElementById('camperStart').hidden")
 assert [x['url'] for x in page.evaluate("calls.filter(x=>x.method==='POST')")]==['/api/camper/start','/api/camper/stop']
 assert '手動停止' in page.locator('#reason').inner_text()
 for width in [1536,390,320]:
  page.set_viewport_size({'width':width,'height':844})
  assert page.locator('.v738-camp-actions').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),width
 assert not errors,errors
 b.close()
 print('PASS V7.4.8 renewal phases, adoption with unknown drive, stale and driving blocked, navigation, recovery, confirmed start/stop, mobile')
