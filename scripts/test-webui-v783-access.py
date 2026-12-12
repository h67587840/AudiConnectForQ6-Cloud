"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=os.getenv('START_AUTH')=='1',blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':1000},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);f=root/u.path.lstrip('/')
  if u.hostname=='local.test' and f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate("""r=>{window.mockResponse=r;window.mockResponse.accessPinConfigured=true;window.mockResponse.snapshot.fields=[{id:'door_lock',display:'已上鎖',quality:'ok',capturedAt:new Date(Date.now()-3600000).toISOString()}];window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(url==='/api/vehicle/read'||url.startsWith('/api/access/')){const cmd=url.split('/').pop();mockOp={id:body.requestId,command:cmd,state:'running',createdAt:new Date().toISOString()};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;if(cmd!=='read')mockResponse.status.lockCommand={action:cmd,result:'preflight'};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}""",response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 if os.getenv('START_AUTH')!='1':
  page.wait_for_function('status!==null&&!accountReady()')
  page.wait_for_timeout(2200)
  assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/read').length")==0
  page.evaluate('mockResponse.auth.hasTokens=true;update()')
 page.wait_for_function("mockOp?.command==='read'")
 assert page.locator('#readProgress').is_visible()
 def complete_read(display='已上鎖'):
  page.evaluate("d=>{mockResponse.snapshot.fields=[{id:'door_lock',display:d,quality:'ok',capturedAt:new Date(Date.now()-3600000).toISOString()}];mockResponse.snapshot.savedAt=new Date().toISOString();mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';}",display)
 complete_read()
 page.wait_for_function('readTerminal()')
 page.locator('#readProgressClose').click()
 page.wait_for_function("!document.getElementById('v713LockCockpit').disabled")
 page.wait_for_timeout(2200)
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/read').length")==1
 assert page.locator('#v713LockCockpit').inner_text()=='解鎖'
 for i,(action,result,title,display) in enumerate([('unlock','already_unlocked','車子已解鎖','未上鎖'),('lock','vehicle_confirmed','已成功上鎖','已上鎖')],1):
  page.locator('#v713LockCockpit').click();page.wait_for_function('a=>mockOp?.command===a',arg=action)
  assert page.locator('#v729AccessProgress').is_visible()
  assert page.locator('#v729AccessTitle').inner_text()==('遠端上鎖車門' if action=='lock' else '遠端解鎖車門')
  assert page.locator('#v729AccessDetail').is_hidden()
  assert page.locator('#v729AccessClose').is_hidden()
  assert page.locator('#v729AccessProgress .read-progress-track').evaluate("e=>getComputedStyle(e,'::after').animationName")=='v760-flow'
  for width in [320,375,768,1536]:
   page.set_viewport_size({'width':width,'height':1000})
   assert page.locator('#v729AccessProgress').evaluate('e=>e.getBoundingClientRect().width<=innerWidth&&e.scrollWidth<=e.clientWidth+1')
  if action=='lock' and os.getenv('V760_ACCESS'):page.locator('#v729AccessProgress').screenshot(path=os.environ['V760_ACCESS'])
  page.evaluate("mockResponse.status.lockCommand.result='waking';update()")
  page.wait_for_function("document.getElementById('v729AccessState').textContent==='正在連線至車輛……'")
  page.evaluate("mockResponse.status.lockCommand.result='wake_confirming';update()")
  page.wait_for_function("document.getElementById('v729AccessState').textContent==='正在連線至車輛……'")
  page.evaluate("mockResponse.status.lockCommand.result='wake_cooldown_rechecking';update()")
  page.wait_for_function("document.getElementById('v729AccessState').textContent==='正在連線至車輛……'")
  page.evaluate("mockResponse.status.lockCommand.result='wake_rechecking';update()")
  page.wait_for_function("document.getElementById('v729AccessState').textContent==='正在確認車況……'")
  posts=page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/'))")
  assert len(posts)==i and set(posts[-1]['body'])=={'requestId','confirmedParked'}
  assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/read').length")==i
  if i==2:
   page.evaluate("window.realNow=Date.now;Date.now=()=>realNow()+31000;mockResponse.status.lockCommand.result='confirming';update()")
   page.wait_for_function("!document.getElementById('v729AccessClose').hidden")
   page.locator('#v729AccessClose').click()
   assert page.locator('#v729AccessProgress').is_hidden()
   assert page.locator('#v713LockCockpit').is_disabled()
   assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==i
   page.evaluate("Date.now=realNow")
  page.evaluate("r=>{mockResponse.status.lockCommand.result=r;mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';mockOp.result=r;}",result)
  page.wait_for_function("t=>document.getElementById('v729AccessState').textContent===t",arg=title)
  if i==1:
   page.wait_for_timeout(3500)
   assert page.locator('#v729AccessProgress').is_visible()
   assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/read').length")==i
  page.wait_for_function("!document.getElementById('v729AccessProgress').open&&mockOp?.command==='read'")
  assert page.locator('#v713LockCockpit').is_disabled()
  complete_read(display)
  page.wait_for_function("t=>!document.getElementById('v713LockCockpit').disabled&&document.getElementById('v713LockCockpit').textContent===t",arg='上鎖' if display=='未上鎖' else '解鎖')
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/read').length")==3
 for error,state,title in [('vehicle_running','failed','電門尚未熄火'),('lock_unconfirmed','outcome_unknown','車門狀態尚未確認'),('lock_timeout','failed','門鎖操作未完成')]:
  before=page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")
  page.locator('#v713LockCockpit').click();page.wait_for_function("mockOp?.command==='unlock'")
  page.evaluate("([e,s])=>{mockResponse.status.lockCommand.result=s==='outcome_unknown'?'unconfirmed':'failed';mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state=s;mockOp.error=e;}",[error,state])
  page.wait_for_function("t=>document.getElementById('v729AccessState').textContent===t",arg=title)
  assert page.locator('#v729AccessClose').is_visible()
  page.locator('#v729AccessClose').click();page.wait_for_function("mockOp?.command==='read'");complete_read('已上鎖')
  page.wait_for_function("!document.getElementById('v713LockCockpit').disabled")
  assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==before+1
 before=page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")
 page.locator('#v713LockCockpit').click();page.wait_for_function("mockOp?.command==='unlock'")
 page.evaluate("window.realNow=Date.now;Date.now=()=>realNow()+66000")
 page.wait_for_function("document.getElementById('v729AccessState').textContent==='門鎖操作未確認'")
 page.evaluate("Date.now=realNow;mockResponse.status.busy=false;mockResponse.status.operationId=null")
 page.locator('#v729AccessClose').click();page.wait_for_function("mockOp?.command==='read'");complete_read('已上鎖')
 page.wait_for_function("!document.getElementById('v713LockCockpit').disabled")
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==before+1
 page.evaluate('mockResponse.auth.hasTokens=false;update()')
 page.wait_for_function('!accountReady()')
 page.evaluate('mockResponse.auth.hasTokens=true;update()')
 page.wait_for_function("calls.filter(x=>x.url==='/api/vehicle/read').length===8")
 complete_read()
 page.wait_for_function('readTerminal()')
 assert not errors,errors
 b.close()
print('PASS V7.8.3 mock: running / unknown / pre-send timeout / 65-second local deadline; access background after 30s, one POST, one post-read, no-op, normal 5-second close, auth.')
