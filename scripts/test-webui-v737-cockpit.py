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

 # V7.3.7 badge: confirmed value, stale/unknown, responsive navigation.
 badge=page.locator('#v737ClimateModeBadge')
 assert badge.is_visible() and badge.get_attribute('data-tone')=='unknown'
 assert page.locator('#v716ClimateMode').inner_text()=='待確認'
 assert page.locator('.v716-climate-mode').count()==0
 assert page.locator('#v732CockpitUnlock').is_visible()
 def mode(value, tone, label, age=0, quality='ok'):
  page.evaluate("""([value,age,quality])=>{mockResponse.snapshot.fields=[{id:'climate_mode',group:'climate',display:value,quality,capturedAt:new Date(Date.now()-age).toISOString()}];update()}""",[value,age,quality])
  page.wait_for_function("([tone,label])=>document.getElementById('v737ClimateModeBadge').dataset.tone===tone&&document.getElementById('v716ClimateMode').textContent===label",arg=[tone,label],timeout=6000)
 mode('Comfort','comfort','舒適模式')
 assert badge.evaluate("e=>e.parentElement.classList.contains('v706-climate-heading')")
 assert page.locator('#v70ClimateMode').text_content()=='舒適模式'
 mode('Economy','eco','節能模式')
 mode('自動','auto','自動')
 mode('cooling','snow','冷氣')
 mode('Comfort','stale','舒適模式',1900000)
 assert page.locator('#v737ClimateModeStale').is_visible()
 mode('unknown','unknown','待確認',0,'unrecognized')
 assert page.locator('#v737ClimateModeStale').is_hidden()
 mode('Comfort','comfort','舒適模式')
 badge.click(); assert page.locator('#climatecenter').is_visible()
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 page.evaluate("document.getElementById('tab-vehicle').click()")
 assert page.locator('#v710ClimateStatus').is_hidden()
 assert page.locator('#v706CockpitClimate .v706-climate-heading #v719ClimateStateIcon').is_visible()
 assert page.locator('#v719ClimateStateIcon').get_attribute('data-icon')=='power'
 assert page.locator('#vcCampCard').is_visible() and page.locator('#scCampEstimate').is_hidden()
 assert page.locator('.v720-secondary-grid').locator(':scope > *').count()==2
 page.wait_for_function("document.getElementById('vcCampCard').dataset.state==='idle'",timeout=7000)
 page.locator('#vcCampCard').click();assert page.locator('#camper').is_visible()
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 page.evaluate("document.getElementById('tab-vehicle').click()")
 page.evaluate("mockResponse.status.observation.state='on';mockResponse.status.observation.capturedAt=new Date().toISOString();mockResponse.status.camper={active:true,phase:'running',cycles:2,remainingSeconds:7200,totalMinutes:120,minBatteryPercent:20};update()")
 page.wait_for_function("document.getElementById('vcCampCard').dataset.state==='active'")
 assert page.locator('#scCamp').inner_text()=='運作中'
 assert page.locator('#scCampEstimate').is_visible()
 assert page.locator('#v736CampClock').inner_text()==page.locator('#v3CampTime').text_content()
 # Model the real server countdown; verify local ticking between polls and during tab suspension.
 page.evaluate("""()=>{const original=fetch;const started=performance.now();window.mockCampBase=7200;window.fetch=async(...args)=>{if(args[0]==='/api/status'&&mockResponse.status.camper.active){mockResponse.status.camper.remainingSeconds=Math.max(0,mockCampBase-(performance.now()-started)/1000)}return original(...args)}}""")
 def secs():return sum(int(v)*60**(2-i) for i,v in enumerate(page.locator('#v736CampClock').inner_text().split(':')))
 first=secs();page.wait_for_timeout(3200);assert 2<=first-secs()<=5,(first,secs())
 assert page.locator('#v736CampClock').inner_text()==page.locator('#v3CampTime').text_content()
 assert float(page.locator('#v736CampArc').get_attribute('stroke-dasharray').split()[0])<100

 assert page.locator('#v719ClimateStateIcon').get_attribute('data-tone')=='on'
 assert page.locator('#v719ClimateStateIcon svg[data-kind=fan]').evaluate("e=>getComputedStyle(e).animationName")=='v719-fan'
 if os.getenv('V737_ON'):page.locator('#v706CockpitClimate').screenshot(path=os.environ['V737_ON'],animations='disabled')
 if os.getenv('V737_COCKPIT'):page.screenshot(path=os.environ['V737_COCKPIT'],animations='disabled',full_page=True)
 for theme in ['rssport','cockpit','dark','white','racing']:
  page.evaluate('t=>document.documentElement.dataset.theme=t',theme)
  for width in [1536,768,390,320]:
   page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(50)
   assert page.locator('#vcCampCard').is_visible(),(theme,width)
   assert badge.is_visible() and badge.evaluate('e=>e.scrollWidth<=e.clientWidth+2'),(theme,width)
   assert page.locator('#v706CockpitClimate').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),(theme,width)
 # Energy-limited countdown (fresh report); zero must not claim the car has stopped.
 page.evaluate("mockResponse.status.camper.minBatteryPercent=46.9;mockResponse.status.observation.batteryAt=new Date().toISOString();update()")
 page.wait_for_function("document.getElementById('v736CampClock').textContent!=='—'&&document.getElementById('v736CampClock').textContent.startsWith('00:')")
 energy=secs();assert energy<600,energy
 page.wait_for_timeout(2200);assert 1<=energy-secs()<=4,(energy,secs())
 page.evaluate("mockCampBase=0;mockResponse.status.camper.minBatteryPercent=20;update()")
 page.wait_for_function("document.getElementById('v736CampClock').textContent==='00:00:00'")
 assert page.locator('#vcCampCard').get_attribute('data-state')=='pending'
 assert '待確認' in page.locator('#scCamp').inner_text()
 page.evaluate("mockCampBase=7200;update()")
 page.wait_for_function("document.getElementById('vcCampCard').dataset.state==='active'")
 page.evaluate("mockResponse.status.camper.phase='renewing';mockResponse.status.observation.capturedAt=new Date(Date.now()-200000).toISOString();update()")
 page.wait_for_function("document.getElementById('vcCampCard').dataset.state==='pending'")
 assert page.locator('#scCamp').inner_text()=='接續中'
 assert page.locator('#v719ClimateStateIcon').get_attribute('data-tone')=='stale'
 assert page.locator('#v719ClimateStateIcon svg[data-kind=fan]').evaluate("e=>getComputedStyle(e).animationName")=='none'
 page.evaluate("mockResponse.auth.hasTokens=false;update()")
 page.wait_for_function("document.getElementById('vcCampCard').dataset.state==='unknown'")
 assert page.locator('#scCampEstimate').is_hidden()
 assert badge.get_attribute('data-tone')=='unknown' and page.locator('#v716ClimateMode').inner_text()=='待確認'
 assert page.locator('#vcCampCard').is_enabled()
 assert page.locator('#v719ClimateStateIcon').get_attribute('data-icon')=='unknown'
 page.evaluate("mockResponse.auth.hasTokens=true;mockResponse.status.camper={active:false,phase:'idle',cycles:0};mockResponse.status.observation.state='off';mockResponse.status.observation.capturedAt=new Date().toISOString();update()")
 page.wait_for_function("document.getElementById('vcCampCard').dataset.state==='idle'")
 assert page.locator('#scCamp').is_hidden() and page.locator('#scCampEstimate').is_hidden()
 assert page.locator('#v719ClimateStateIcon').get_attribute('data-icon')=='power'
 assert page.evaluate("calls.filter(x=>x.method==='POST'&&!['/api/vehicle/read','/api/vehicle/identity'].includes(x.url)).length")==0, page.evaluate("calls.filter(x=>x.method==='POST')")
 assert not errors,errors
 b.close()
print('PASS V7.3.7: mode badge, verified/stale/unknown, heading navigation, relocated fan, animation, stale, unknown, navigation only, local countdown, estimate parity, active/pending/idle/unauthorized, 5 themes and 4 widths')
