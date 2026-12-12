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
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({method:opts?.method||'GET',url,body});if(url.startsWith('/api/access-settings/')){const action=url.split('/').pop();if(action==='save')mockResponse.accessDemoConfigured=!window.failPinSave&&body.pin==='1234';if(action==='remove')mockResponse.accessDemoConfigured=false;return {ok:true,json:async()=>({configured:mockResponse.accessDemoConfigured,canSave:true,simulation:true,liveWrite:false})};}if(url==='/api/vehicle/stop'&&opts?.method==='POST'){mockOp={id:body.requestId,command:'stop',state:'running'};mockResponse.status.busy=true;return {ok:true,json:async()=>mockOp};}if(url==='/api/vehicle/start'&&opts?.method==='POST'){mockOp={id:body.requestId,command:'start',state:'running'};mockResponse.status.busy=true;mockResponse.status.temperatureCommand={result:'confirming',targetC:body.targetTemperatureC};return {ok:true,json:async()=>mockOp};}if(url.startsWith('/api/access/')&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.lockCommand={action,result:'running'};return {ok:true,json:async()=>mockOp};}return {ok:true,json:async()=>url==='/api/status'?mockResponse:url.startsWith('/api/operations/')?mockOp:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 # No real PIN is ever sent by the UI on door commands.
 page.evaluate("mockResponse.status.mode='live';mockResponse.status.lockControlMode='cariad';mockResponse.auth={hasTokens:true,blocked:false};mockResponse.accessPinConfigured=false;update()")
 page.wait_for_function("document.getElementById('v713LockCockpit').disabled && document.getElementById('v713LockCockpitResult').textContent.includes('S-PIN')")
 # Cached timestamp older than 3 minutes, then completely missing: explicit actions remain available.
 page.evaluate("mockResponse.accessPinConfigured=true;mockResponse.status.observation.driveState='unknown';mockResponse.snapshot.fields[0].capturedAt=new Date(Date.now()-3600000).toISOString();update()")
 page.wait_for_function("!document.getElementById('v713LockCockpit').disabled && !document.getElementById('v713LockCockpitUnlock').disabled")
 assert page.locator('#v713LockCockpit').inner_text()=='上鎖' and page.locator('#v713LockCockpitUnlock').inner_text()=='解鎖'
 page.evaluate("mockResponse.snapshot.fields.push({id:'climatizationAtUnlock',display:'啟用',quality:'ok',capturedAt:new Date().toISOString()});update()")
 page.wait_for_function("document.getElementById('v713LockCockpitResultClimateHint').textContent.includes('啟用')")
 page.locator('#v713LockCockpitUnlock').click();page.wait_for_function("mockResponse.status.busy")
 posts=page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/'))");assert len(posts)==1 and posts[0]['url']=='/api/access/unlock' and posts[0]['body']['confirmedParked']==False and set(posts[0]['body'])=={'requestId','confirmedParked'}
 assert page.evaluate("calls.filter(x=>x.method==='POST'&&x.url.startsWith('/api/vehicle/')).length")==0
 assert page.locator('#v713LockCockpit').is_disabled() and page.locator('#v713LockCockpitUnlock').is_disabled()
 page.evaluate("mockResponse.status.busy=false;mockResponse.status.lockCommand={action:'unlock',result:'unconfirmed',at:new Date().toISOString()};mockOp.state='outcome_unknown';mockOp.error='lock_unconfirmed';mockResponse.snapshot.fields=[];update()")
 page.wait_for_function("!document.getElementById('v713LockCockpit').disabled && document.getElementById('v713LockCockpitResult').textContent.includes('勿連續重送')")
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==1
 page.locator('#v713LockCockpit').click();page.wait_for_function("mockResponse.status.busy")
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).map(x=>x.url)")==['/api/access/unlock','/api/access/lock']
 page.evaluate("mockResponse.status.busy=false;mockResponse.status.lockCommand={action:'lock',result:'vehicle_confirmed'};mockResponse.snapshot.fields=[{id:'door_lock',display:'已上鎖',quality:'ok',capturedAt:new Date().toISOString()}];mockResponse.status.observation.driveState='on';mockOp.state='succeeded';update()")
 page.wait_for_function("document.getElementById('v713LockCockpit').disabled && document.getElementById('v713LockCockpitUnlock').disabled")
 page.evaluate("mockResponse.status.observation.driveState='off';update()")
 page.wait_for_function("!document.getElementById('v713LockCockpit').disabled")
 # V7.2.5 visual regression: both buttons share one row, green/red, all themes and screen sizes.
 def assert_pair(start,stop):
  a=page.locator(start); z=page.locator(stop); x=a.bounding_box(); y=z.bounding_box()
  assert x and y and abs(x['y']-y['y'])<1 and abs(x['width']-y['width'])<2 and x['x']+x['width']<=y['x']+1,(start,x,y)
  assert a.evaluate("e=>getComputedStyle(e).backgroundColor")=="rgb(21, 128, 61)"
  assert z.evaluate("e=>getComputedStyle(e).backgroundColor")=="rgb(185, 28, 28)"
  assert a.evaluate("e=>e.scrollWidth<=e.clientWidth+1") and z.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
 page.wait_for_function("!document.getElementById('v706Climate').disabled && !document.getElementById('v706ClimateStop').disabled")
 for theme in ['rssport','cockpit','dark','white','racing']:
  page.evaluate("theme=>document.documentElement.dataset.theme=theme",theme)
  for width in [1536,1024,768,390,320]:
   page.set_viewport_size({'width':width,'height':960})
   page.locator('#v706Climate').scroll_into_view_if_needed()
   assert_pair('#v706Climate','#v706ClimateStop')
   page.locator('#v706CockpitClimate .v706-climate-heading').click()
   page.locator('#v70Climate').scroll_into_view_if_needed()
   assert_pair('#v70Climate','#v70ClimateStop')
   page.evaluate("document.querySelector('[data-tab=vehicle]')?.click()")
   if not page.locator('#v706Climate').is_visible():
    page.evaluate("document.getElementById('tab-vehicle')?.click()")
   page.locator('#v706Climate').wait_for(state='visible')
 page.set_viewport_size({'width':1536,'height':960});page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.evaluate('window.scrollTo(0,0)')
 if os.getenv('V725_SCREENSHOT'):page.screenshot(path=os.environ['V725_SCREENSHOT'],full_page=True,animations='disabled')
 print('PASS V7.2.5: two aligned equal-width green/red buttons on cockpit and climate center, five themes, five widths')
 # Explicit START/STOP buttons exist even with a stale/unknown climate report.
 for state in ['off','unknown','on']:
  page.evaluate("state=>{mockResponse.status.observation.state=state;mockResponse.status.observation.capturedAt=new Date(Date.now()-3600000).toISOString();update()}",state)
  page.wait_for_function("state=>document.getElementById('v706Climate').dataset.state===state && !document.getElementById('v706ClimateStop').disabled",arg=state)
  assert page.locator('#v706Climate').inner_text()=='開啟空調' and page.locator('#v706ClimateStop').inner_text()=='關閉空調'
  assert page.locator('#v70Climate').inner_text()=='開啟空調' and page.locator('#v70ClimateStop').inner_text()=='關閉空調'
 page.evaluate("mockResponse.status.observation.state='off';update()")
 page.wait_for_function("document.getElementById('v706ClimateStop').dataset.state==='off'")
 page.locator('#v706ClimateStop').click();page.wait_for_function("mockResponse.status.busy")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/stop').length")==1
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start').length")==0
 page.evaluate("mockResponse.status.busy=false;mockOp.state='succeeded';update()")
 page.wait_for_function("!document.getElementById('v706Climate').disabled")
 # Explicit target is captured in one START request, not a second independent browser request.
 page.locator('#v706Plus').click();page.locator('#v706Climate').click();page.wait_for_function("document.getElementById('climateConfirmModal').open")
 assert '24.5°C' in page.locator('#climateConfirmBody').inner_text()
 page.locator('#climateConfirmCancel').click();assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start').length")==0
 page.locator('#v706Climate').click();page.locator('#climateConfirmSubmit').click();page.wait_for_function("mockResponse.status.busy")
 posts=page.evaluate("calls.filter(x=>x.url==='/api/vehicle/start')");assert len(posts)==1 and posts[0]['body']['targetTemperatureC']==24.5
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/temperature').length")==0
 assert not errors,errors
 b.close()
print('PASS V7.2.5 mock: independent lock/unlock, unlock setting hint, no climate requests on unlock, fixed START/STOP buttons for stale/off/unknown/on, STOP dispatch, START target, PIN and driving guards.')
