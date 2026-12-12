"""Offline mock browser test. No requests reach Audi, no actual PIN."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
import re, os, mimetypes
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=3)).isoformat()
def lock(value,stamp=now):return dict(id='door_lock',path='/simulation/door_lock',group='access',label='車門鎖',display=value,quality='ok',capturedAt=stamp)
response=dict(accessDemoConfigured=False,csrf='test',status=dict(mode='simulation',lockControlMode='simulation',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=False,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[lock('已上鎖')]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':960},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url)
  if u.hostname!='local.test':r.abort();return
  f=root/u.path.lstrip('/') if u.path!='/' else root/'index.html'
  if f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.fulfill(status=404,body='')
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({method:opts?.method||'GET',url,body});if(url.startsWith('/api/access-settings/')){const action=url.split('/').pop();if(action==='save')mockResponse.accessDemoConfigured=!window.failPinSave&&body.pin==='1234';if(action==='remove')mockResponse.accessDemoConfigured=false;return {ok:true,json:async()=>({configured:mockResponse.accessDemoConfigured,canSave:true,simulation:true,liveWrite:false})};}if(url==='/api/vehicle/start'&&opts?.method==='POST'){mockOp={id:body.requestId,command:'start',state:'running'};mockResponse.status.busy=true;mockResponse.status.temperatureCommand={result:'confirming',targetC:body.targetTemperatureC};return {ok:true,json:async()=>mockOp};}if(url.startsWith('/api/access/')&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.lockCommand={action,result:'running'};return {ok:true,json:async()=>mockOp};}return {ok:true,json:async()=>url==='/api/status'?mockResponse:url.startsWith('/api/operations/')?mockOp:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 # No real PIN is ever sent by the UI on door commands.
 page.evaluate("mockResponse.status.mode='live';mockResponse.status.lockControlMode='cariad';mockResponse.auth={hasTokens:true,blocked:false};mockResponse.accessPinConfigured=false;update()")
 page.wait_for_function("document.getElementById('v713LockCockpit').disabled && document.getElementById('v713LockCockpitResult').textContent.includes('S-PIN')")
 page.evaluate("mockResponse.accessPinConfigured=true;mockResponse.status.observation.driveState='unknown';update()")
 check=page.locator('#v713LockCockpit').locator('..').locator('input[type=checkbox]')
 check.wait_for(state='visible');assert page.locator('#v713LockCockpit').is_disabled()
 check.check();page.wait_for_function("!document.getElementById('v713LockCockpit').disabled")
 page.locator('#v713LockCockpit').click();page.wait_for_function("mockResponse.status.busy")
 posts=page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/'))");assert len(posts)==1 and posts[0]['url']=='/api/access/unlock' and set(posts[0]['body'])=={'requestId','confirmedParked'}
 assert page.locator('#vcLock').inner_text()=='已上鎖' and page.locator('#v713LockCockpit').is_disabled()
 page.evaluate("mockResponse.status.busy=false;mockResponse.status.lockCommand={action:'unlock',result:'unconfirmed',at:new Date().toISOString()};mockOp.state='outcome_unknown';mockOp.error='lock_unconfirmed';update()")
 page.wait_for_function("document.getElementById('v713LockCockpit').textContent==='請讀取車況'")
 assert page.locator('#v713LockCockpit').is_disabled()
 page.evaluate("mockResponse.status.lockCommand={action:'unlock',result:'vehicle_confirmed'};mockResponse.snapshot.fields[0].display='未上鎖';mockResponse.snapshot.fields[0].capturedAt=new Date(Date.now()-1000).toISOString();mockResponse.status.observation.driveState='off';update()")
 page.wait_for_function("document.getElementById('v713LockCockpit').textContent==='上鎖' && !document.getElementById('v713LockCockpit').disabled")
 page.locator('#v713LockCockpit').click();page.wait_for_function("mockResponse.status.busy")
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).map(x=>x.url)")==['/api/access/unlock','/api/access/lock']
 page.evaluate("mockResponse.status.busy=false;mockResponse.status.lockCommand={action:'lock',result:'vehicle_confirmed'};mockResponse.snapshot.fields[0].display='已上鎖';mockOp.state='succeeded';update()")
 page.wait_for_function("!document.getElementById('v713LockCockpit').disabled")
 # Explicit target is captured in one START request, not a second independent browser request.
 page.locator('#v706Plus').click();page.locator('#v706Climate').click();page.wait_for_function("document.getElementById('climateConfirmModal').open")
 assert '24.5°C' in page.locator('#climateConfirmBody').inner_text()
 page.locator('#climateConfirmCancel').click();assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start').length")==0
 page.locator('#v706Climate').click();page.locator('#climateConfirmSubmit').click();page.wait_for_function("mockResponse.status.busy")
 posts=page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start')");assert len(posts)==1 and posts[0]['body']['targetTemperatureC']==24.5
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/temperature').length")==0
 assert not errors,errors
 b.close()
print('PASS V7.2.2 mock: live PIN gate, parked attestation, no PIN in command, pending/no optimistic change, unknown guard, confirmed lock/unlock, one-click target, cancel and exact request.')
