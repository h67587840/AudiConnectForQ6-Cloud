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
 page.evaluate("""r=>{window.mockResponse=r;window.mockResponse.accessPinConfigured=true;window.mockResponse.snapshot.fields=[{id:'door_lock',display:'已上鎖',quality:'ok',capturedAt:new Date(Date.now()-3600000).toISOString()}];window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(url==='/api/vehicle/read'||url.startsWith('/api/access/')){const cmd=url.split('/').pop();mockOp={id:body.requestId,command:cmd,state:'running',createdAt:new Date().toISOString()};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;if(cmd!=='read')mockResponse.status.lockCommand={action:cmd,result:'preflight'};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}""",response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()&&!document.getElementById('v713LockCockpit').disabled")
 assert page.locator('#v713LockCockpit').inner_text()=='解鎖'
 assert page.locator('#v713LockCockpitUnlock').count()==0
 page.locator('#v713LockCockpit').click();page.wait_for_function("mockOp?.command==='read'")
 assert page.locator('#v729AccessProgress').is_visible()
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==0
 # The fresh read changes the previously displayed direction. Explicitly select the new direction.
 page.evaluate("mockResponse.snapshot.fields[0].display='未上鎖';mockResponse.snapshot.savedAt=new Date().toISOString();mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded'")
 page.wait_for_function("!document.getElementById('v729AccessAction').hidden")
 assert page.locator('#v729AccessAction').inner_text()=='上鎖'
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==0
 page.locator('#v729AccessAction').click();page.wait_for_function("mockOp?.command==='lock'")
 posts=page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/'))")
 assert len(posts)==1 and set(posts[0]['body'])=={'requestId','confirmedParked'}
 page.evaluate("mockResponse.status.lockCommand.result='confirming';update()")
 page.wait_for_function("document.getElementById('v729AccessState').textContent==='正在確認車端門鎖'")
 page.evaluate("mockResponse.status.lockCommand.result='vehicle_confirmed';mockResponse.status.lockCommand.refreshState='reading';update()")
 page.wait_for_function("document.getElementById('v729AccessState').textContent.includes('正在更新車況')")
 page.evaluate("mockResponse.status.lockCommand.refreshState='saved';mockResponse.snapshot.fields[0].display='已上鎖';mockResponse.snapshot.savedAt=new Date().toISOString();mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded';mockOp.result='vehicle_confirmed'")
 page.wait_for_function("document.getElementById('v729AccessState').textContent==='已確認實車上鎖'")
 page.wait_for_function("!document.getElementById('v729AccessProgress').open")
 assert page.locator('#v713LockCockpit').inner_text()=='解鎖'
 # Unknown state never triggers a write.
 page.locator('#v713LockCockpit').click();page.wait_for_function("mockOp?.command==='read'")
 page.evaluate("mockResponse.snapshot.fields=[];mockResponse.snapshot.savedAt=new Date().toISOString();mockResponse.status.busy=false;mockResponse.status.operationId=null;mockOp.state='succeeded'")
 page.wait_for_function("document.getElementById('v729AccessState').textContent==='無法確認門鎖狀態'")
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==1
 page.locator('#v729AccessClose').click()
 page.wait_for_function("document.getElementById('v713LockCockpit').textContent==='讀取門鎖狀態'")
 assert not errors,errors
 b.close()
print('PASS V7.2.9 mock: read before action, direction changes without automatic write, no PIN in browser command, progress, refresh, automatic close, unknown state.')
