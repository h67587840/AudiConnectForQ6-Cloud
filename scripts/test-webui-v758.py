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

 # All manual wake entrances are hidden; the nodes are retained for existing bindings.
 for id in ['v70Wake','quick-refresh','campWakeStatus']:
  assert page.locator('#'+id).evaluate("e=>e.hidden&&getComputedStyle(e).display==='none'")
 for theme in ['rssport','cockpit','classic']:
  page.evaluate("t=>document.documentElement.dataset.theme=t",theme)
  for width in [1920,1536,1024,768,540,390,320]:
   page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(60)
   for id in ['v70Read','scFull']:
    btn=page.locator('#'+id);assert btn.is_visible(),(theme,width,id)
    assert btn.locator('span').is_hidden() and btn.locator('svg').is_visible()
    assert btn.get_attribute('aria-label') and btn.get_attribute('title')
    box=btn.bounding_box();assert box['height']>=44,(theme,width,id,box)
    assert box['x']>=0 and box['x']+box['width']<=width+1,(theme,width,id,box)
   assert page.locator('#v70Wake').is_hidden()
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.set_viewport_size({'width':1536,'height':900})
 # Test fullscreen entry and exit using real browser fullscreen API.
 page.locator('#scFull').click();page.wait_for_function("!!document.fullscreenElement&&document.getElementById('scFull').title==='離開全螢幕'")
 assert page.locator('#scFull').get_attribute('aria-label')=='離開全螢幕'
 page.locator('#scFull').click();page.wait_for_function("!document.fullscreenElement&&document.getElementById('scFull').title==='全螢幕'")
 assert page.locator('#scFull').get_attribute('aria-label')=='全螢幕'
 # Successful read via the real UI event and API route, mocked simulation data.
 page.evaluate("""()=>{mockResponse.status.mode='simulation';const orig=fetch;window.fetch=async(url,opts)=>{if(url==='/api/vehicle/read'&&opts?.method==='POST'){const body=JSON.parse(opts.body);calls.push({url,body,method:'POST'});const stamp=new Date().toISOString();mockOp={id:body.requestId,command:'read',state:'succeeded',createdAt:stamp};mockResponse.snapshot={savedAt:stamp,complete:true,observation:mockResponse.status.observation,fields:[{id:'battery',quality:'ok',number:47,display:'47%',capturedAt:stamp},{id:'range',quality:'ok',number:300,display:'300 km',capturedAt:stamp},{id:'door_lock',quality:'ok',display:'已上鎖',capturedAt:stamp},{id:'climate',quality:'ok',display:'已關閉',capturedAt:stamp}]};return {ok:true,json:async()=>structuredClone(mockOp)};}return orig(url,opts);};return update();}""")
 page.locator('#v70Read').click();page.wait_for_function("readTracking?.phase==='success'")
 assert page.locator('#readProgressState').inner_text()=='車況讀取完成'
 assert page.locator('#message').is_hidden()
 assert page.evaluate("calls.filter(c=>c.method==='POST'&&c.url==='/api/vehicle/read').length")==1
 if page.locator('#readProgress').is_visible():page.locator('#readProgressDone').click()
 page.evaluate("showMessage('車況未完成讀取')")
 assert page.locator('#message').is_visible()
 page.evaluate("showMessage('車況讀取完成')")
 assert page.locator('#message').is_hidden()
 assert not errors,errors
 b.close();print('PASS V7.5.8 icon-only read/fullscreen, read modal, hidden routine status/manual wake, 21 responsive layouts')
