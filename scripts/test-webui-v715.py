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
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({method:opts?.method||'GET',url,body});if(url.startsWith('/api/access-settings/')){const action=url.split('/').pop();if(action==='save')mockResponse.accessDemoConfigured=body.pin==='1234';if(action==='remove')mockResponse.accessDemoConfigured=false;return {ok:true,json:async()=>({configured:mockResponse.accessDemoConfigured,canSave:true,simulation:true,liveWrite:false})};}if(url.startsWith('/api/access/')&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.lockCommand={action,result:'running'};return {ok:true,json:async()=>mockOp};}return {ok:true,json:async()=>url==='/api/status'?mockResponse:url.startsWith('/api/operations/')?mockOp:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("document.getElementById('v713LockCockpit').textContent==='解鎖'")
 assert page.locator('#v713LockCockpit').is_disabled()
 page.locator('#accountMenu summary').click();page.locator('#v714PinSettingsOpen').click()
 page.wait_for_function("!document.getElementById('v714PinInput').disabled")
 page.locator('#v714PinInput').fill('1111');page.locator('#v714PinConsent').check();assert page.locator('#v714PinSave').is_disabled()
 page.locator('#v714PinInput').fill('1234');page.locator('#v714PinSave').click();page.wait_for_function("mockResponse.accessDemoConfigured && document.getElementById('v714PinStatus').textContent.startsWith('已設定')")
 assert page.locator('#v714PinInput').input_value()==''
 
 page.locator('#v714PinClose').click();page.wait_for_function("!document.getElementById('v713LockCockpit').disabled")
 assert page.locator('#v713LockModal').count()==0
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==0
 page.locator('#v713LockCockpit').click();page.wait_for_function("mockResponse.status.busy")
 assert page.locator('#vcLock').inner_text()=='已上鎖';assert page.locator('#v713LockCockpit').is_disabled()
 posts=page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/'))");assert len(posts)==1 and posts[0]['url']=='/api/access/unlock' and set(posts[0]['body'])=={'requestId','confirmedParked'}
 page.evaluate('''f=>{mockResponse.status.busy=false;mockResponse.status.lockCommand={action:'unlock',result:'simulation_confirmed'};mockResponse.snapshot.fields=[f];mockOp.state='succeeded';return update()}''',lock('未上鎖'))
 page.wait_for_function("document.getElementById('v713LockCockpit').textContent==='上鎖' && !document.getElementById('v713LockCockpit').disabled")
 page.locator('#vcLockCard').click();assert page.locator('#v713LockGuard').is_visible();assert page.locator('#v713LockGuard').inner_text()=='上鎖'
 page.locator('#v713LockGuard').click();page.wait_for_function("mockResponse.status.busy")
 page.evaluate('''f=>{mockResponse.status.busy=false;mockResponse.status.lockCommand={action:'lock',result:'simulation_confirmed'};mockResponse.snapshot.fields=[f];mockOp.state='succeeded';return update()}''',lock('已上鎖'))
 page.wait_for_function("!document.getElementById('v713LockGuard').disabled")
 assert page.locator('#v713LockGuard').inner_text()=='解鎖'
 page.locator('#accountMenu summary').click();page.locator('#v714PinSettingsOpen').click();page.wait_for_function("!document.getElementById('v714PinRemove').disabled")
 page.once('dialog',lambda d:d.accept());page.locator('#v714PinRemove').click();page.wait_for_function("!mockResponse.accessDemoConfigured && document.getElementById('v714PinStatus').textContent==='尚未設定'")
 page.locator('#v714PinClose').click();assert page.locator('#v713LockGuard').is_disabled()
 page.evaluate("mockResponse.accessDemoConfigured=true;update()")
 for mode in ['running','recovery','camper','stale','live']:
  page.evaluate('''mode=>{const s=mockResponse.status;s.mode=mode==='live'?'live':'simulation';s.lockControlMode=mode==='live'?'unverified':'simulation';mockResponse.auth={hasTokens:mode==='live',blocked:false};s.camper.active=mode==='camper';s.recoveryRequired=mode==='recovery';s.observation.driveState=mode==='running'?'on':'off';mockResponse.snapshot.fields[0].capturedAt=mode==='stale'?'2020-01-01T00:00:00Z':new Date(Date.now()-2000).toISOString();return update()}''',mode)
  page.wait_for_function("document.getElementById('v713LockGuard').disabled")
 assert 'myAudi' in page.locator('#v713LockGuardResult').inner_text()
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==2
 page.locator('#v709Home').click()
 
 for width in [1536,1024,768,390,320]:
  page.set_viewport_size({'width':width,'height':960});assert page.locator('#v713LockCockpit').is_visible();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
 assert not errors,errors
 b.close()
print('PASS V7.1.5: setup once, two direct commands without modal or PIN, remove, live/stale/drive/camper/recovery guard, 5 widths; mock only.')
