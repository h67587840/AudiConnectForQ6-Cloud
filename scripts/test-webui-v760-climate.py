"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[]))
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
 # Stale screen OFF, actual vehicle ON: server reports a read-only no-op.
 page.locator('#v706Climate').click();page.wait_for_function("mockOp?.command==='start'")
 page.evaluate("mockResponse.status.temperatureCommand=null;mockResponse.status.climateCommand={command:'start',result:'preflight'};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='呼叫遠端伺服器……'")
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'waking',cloudState:'not_checked'};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在連線至車輛……'")
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'wake_confirming',cloudState:'accepted',polls:2,httpStatus:200};update()")
 page.wait_for_function("document.getElementById('v727ProgressDetail').textContent.includes('雲端成功與車端時間戳分開確認')")
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'wake_cloud_only',cloudState:'successful',wakeCloudOnly:true};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在確認車況……'")
 assert '尚未確認實車' in page.locator('#v727ProgressDetail').inner_text()
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'wake_cooldown_rechecking',cloudState:'not_checked',polls:1};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在確認車況……'")
 assert '不會重複喚醒' in page.locator('#v727ProgressNote').inner_text()
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'wake_rechecking'};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在確認車況……'")
 page.evaluate("mockResponse.status.observation.state='on';mockResponse.status.observation.remainingMinutes=25;mockResponse.status.climateCommand={command:'start',result:'already_on',refreshState:'saved'};mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';mockOp.result='already_on';update()")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'")
 assert page.locator('#v727ProgressState').inner_text()=='目前空調已啟用'
 assert '未送出開啟空調指令' in page.locator('#v727ProgressDetail').inner_text()
 page.locator('#v727ProgressClose').click();page.wait_for_function("!document.getElementById('v706ClimateStop').disabled")
 # Stale screen ON, actual OFF: no-op, not a successful remote STOP.
 page.locator('#v706ClimateStop').click();page.wait_for_function("mockOp?.command==='stop'&&mockResponse.status.busy")
 page.evaluate("mockResponse.status.climateCommand={command:'stop',result:'preflight'};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='呼叫遠端伺服器……'")
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'waking',cloudState:'not_checked'};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在連線至車輛……'")
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'wake_confirming',cloudState:'accepted',polls:2,httpStatus:200};update()")
 page.wait_for_function("document.getElementById('v727ProgressDetail').textContent.includes('雲端成功與車端時間戳分開確認')")
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'wake_cloud_only',cloudState:'successful',wakeCloudOnly:true};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在確認車況……'")
 assert '尚未確認實車' in page.locator('#v727ProgressDetail').inner_text()
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'wake_cooldown_rechecking',cloudState:'not_checked',polls:1};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在確認車況……'")
 assert '不會重複喚醒' in page.locator('#v727ProgressNote').inner_text()
 page.evaluate("mockResponse.status.climateCommand={command:mockOp.command,result:'wake_rechecking'};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在確認車況……'")
 page.evaluate("mockResponse.status.observation.state='off';mockResponse.status.observation.remainingMinutes=0;mockResponse.status.climateCommand={command:'stop',result:'already_off',refreshState:'saved'};mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';mockOp.result='already_off';update()")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'")
 assert page.locator('#v727ProgressState').inner_text()=='目前空調已關閉'
 assert '未送出關閉空調指令' in page.locator('#v727ProgressDetail').inner_text()
 page.locator('#v727ProgressClose').click();page.wait_for_function("!document.getElementById('v706Climate').disabled")
 # Unknown or stale results fail without claiming success.
 page.locator('#v706Climate').click();page.wait_for_function("mockOp?.command==='start'&&mockResponse.status.busy")
 page.evaluate("mockResponse.status.climateCommand={command:'start',result:'failed'};mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='failed';mockOp.error='wake_cooldown_status_unavailable';update()")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='failed'")
 assert '未送出控制指令' in page.locator('#v727ProgressDetail').inner_text()
 assert '仍無有效回報' in page.locator('#v727ProgressDetail').inner_text()
 page.locator('#v727ProgressClose').click();page.wait_for_function("!document.getElementById('v706Climate').disabled")
 page.evaluate("calls.length=0;mockOp=null;mockResponse.status.climateCommand=null;update()")
 page.locator('#v706Plus').click();page.locator('#v706Climate').click();page.wait_for_function("mockOp?.command==='start'&&document.getElementById('v727ProgressState').textContent==='正在設定空調溫度……'")
 assert page.locator('#v727ClimateProgress').is_visible() and page.locator('#climateConfirmModal').is_hidden()
 assert page.locator('#v727ProgressTarget').text_content()=='24.5°C'
 assert page.locator('#v727ProgressTarget').is_hidden()
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start').length")==1
 assert page.evaluate("calls.find(x=>x.url==='/api/vehicle/start').body.targetTemperatureC")==24.5
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/temperature').length")==0
 page.evaluate("mockResponse.status.temperatureCommand.result='vehicle_confirmed';mockResponse.status.climateCommand={command:'start',result:'confirming',cloudState:'successful',httpStatus:200,polls:2,lastPoll:{climateState:'off'}};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='正在開啟空調……'")
 assert page.locator('#v727ProgressEvidence').inner_text().find('第 2 次查詢')>=0
 assert page.locator('#v727ProgressDetail').is_hidden()
 assert page.locator('#v727ProgressClose').is_hidden()
 assert page.locator('#v727ProgressEvidence').is_hidden()
 assert page.locator('#v727ProgressNote').inner_text()=='正在等待車端回應與確認。'
 assert page.locator('#v727ClimateProgress .read-progress-track').evaluate("e=>getComputedStyle(e,'::after').animationName")=='v760-flow'
 for width in [320,375,768,1536]:
  page.set_viewport_size({'width':width,'height':800})
  assert page.locator('#v727ClimateProgress').evaluate('e=>e.getBoundingClientRect().width<=innerWidth&&e.scrollWidth<=e.clientWidth+1')
 page.set_viewport_size({'width':1536,'height':1000})
 if os.getenv('V727_MODAL'):page.locator('#v727ClimateProgress').screenshot(path=os.environ['V727_MODAL'])
 page.evaluate('climateProgress.started=Date.now()-31000;renderClimateProgress()')
 assert page.locator('#v727ProgressClose').is_visible()

 # Confirm ON; the server now performs a full read under the same operation ID.
 page.evaluate("mockResponse.status.observation={...mockResponse.status.observation,state:'on',capturedAt:new Date(Date.now()-1000).toISOString(),remainingMinutes:30};mockResponse.status.climateCommand={command:'start',result:'vehicle_confirmed',cloudState:'successful',httpStatus:200,polls:3,refreshState:'reading'};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='已成功開啟空調'")
 assert '正在讀取車況' in page.locator('#v727ProgressDetail').inner_text()
 assert page.locator('#v706ClimateStop').is_disabled()
 page.evaluate("mockResponse.status.climateCommand.refreshState='saved';mockResponse.status.busy=false;mockResponse.status.operationId=null;mockResponse.snapshot.savedAt=new Date().toISOString();mockOp.state='succeeded';update()")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'")
 assert '已完成車況讀取' in page.locator('#v727ProgressDetail').inner_text()
 page.locator('#v727ProgressClose').click();page.wait_for_function("!document.getElementById('v706ClimateStop').disabled")
 assert page.locator('#v706Climate').is_hidden() and page.locator('#v706ClimateStop').is_visible()
 a=page.locator('#v716ClimateRemaining').inner_text();assert re.fullmatch(r'\d\d:\d\d',a),a
 page.wait_for_timeout(2200);z=page.locator('#v716ClimateRemaining').inner_text();assert z<a,(a,z)
 assert z==page.locator('#v70ClimateRemaining').text_content()
 assert page.locator('#v706ClimateStop').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(185, 28, 28)'
 if os.getenv('V727_ON'):page.screenshot(path=os.environ['V727_ON'],animations='disabled')
 # Confirm expiration does not fake OFF; user can stop even at zero.
 page.evaluate("mockResponse.status.observation.capturedAt=new Date(Date.now()-1801000).toISOString();update()")
 page.wait_for_function("document.getElementById('v716ClimateRemaining').textContent==='00:00'")
 assert page.locator('#v706ClimateStop').is_visible() and not page.locator('#v706ClimateStop').is_disabled()
 page.locator('#v706CockpitClimate .v706-climate-heading').click();page.locator('#v70ClimateStop').click();page.wait_for_function("mockOp?.command==='stop'&&document.getElementById('v727ClimateProgress').open")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/stop').length")==1
 assert set(page.evaluate("calls.find(x=>x.url==='/api/vehicle/stop').body").keys())=={'requestId'}
 page.evaluate("mockResponse.status.observation={...mockResponse.status.observation,state:'off',capturedAt:new Date(Date.now()-1000).toISOString(),remainingMinutes:0};mockResponse.status.climateCommand={command:'stop',result:'vehicle_confirmed',cloudState:'successful',refreshState:'reading'};update()")
 page.wait_for_function("document.getElementById('v727ProgressState').textContent==='已成功關閉空調'")
 page.evaluate("mockResponse.status.climateCommand.refreshState='failed';mockResponse.status.climateCommand.refreshError='status_unavailable';mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';update()")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='success'")
 assert '車況刷新失敗' in page.locator('#v727ProgressDetail').inner_text();page.locator('#v727ProgressClose').click()
 page.wait_for_function("!document.getElementById('v70Climate').disabled")
 assert page.locator('#v70ClimateStop').is_hidden() and page.locator('#v70Climate').is_visible()
 assert page.locator('#v70Climate').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(21, 128, 61)'
 # Unknown command must not be called successful; recovery STOP is visible even if OFF is cached.
 page.locator('#v70Climate').click();page.wait_for_function("mockOp?.command==='start'&&mockResponse.status.busy")
 page.evaluate("mockResponse.status.busy=false;mockResponse.status.operationId=null;mockResponse.status.recoveryRequired=true;mockResponse.status.climateCommand={command:'start',result:'vehicle_unconfirmed'};mockOp.state='outcome_unknown';mockOp.error='vehicle_confirmation_timeout';update()")
 page.wait_for_function("document.getElementById('v727ProgressIcon').dataset.state==='unknown'")
 assert '尚未確認' in page.locator('#v727ProgressState').inner_text();page.locator('#v727ProgressClose').click()
 assert page.locator('#v70ClimateStop').is_visible()
 assert not errors,errors
 b.close()
print('PASS: preflight progress, ON/OFF no-op messages, stale failure; hidden temperature, combined START, progress stages, confirmed full refresh, countdown/expiry, state-driven buttons, STOP, refresh failure, uncertain result, no standalone writes, no JS errors')
