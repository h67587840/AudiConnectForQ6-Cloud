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
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({method:opts?.method||'GET',url,body});if(url.startsWith('/api/access-settings/')){const action=url.split('/').pop();if(action==='save')mockResponse.accessDemoConfigured=!window.failPinSave&&body.pin==='1234';if(action==='remove')mockResponse.accessDemoConfigured=false;return {ok:true,json:async()=>({configured:mockResponse.accessDemoConfigured,canSave:true,simulation:true,liveWrite:false})};}if(url.startsWith('/api/access/')&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.lockCommand={action,result:'running'};return {ok:true,json:async()=>mockOp};}return {ok:true,json:async()=>url==='/api/status'?mockResponse:url.startsWith('/api/operations/')?mockOp:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("document.getElementById('v713LockCockpit').textContent==='解鎖'")
 assert page.locator('#v713LockCockpit').is_disabled()
 page.locator('#accountMenu summary').click();page.locator('#v714PinSettingsOpen').click()
 page.wait_for_function("!document.getElementById('v714PinInput').disabled")
 page.locator('#v714PinInput').fill('1111');page.locator('#v714PinConsent').check();assert page.locator('#v714PinSave').is_disabled()
 page.evaluate('window.failPinSave=true');page.locator('#v714PinInput').fill('1234');page.locator('#v714PinSave').click();page.wait_for_function("document.getElementById('v714PinMessage').textContent==='設定未完成，請重試。'");assert page.locator('#v714PinSettings').is_visible();assert not page.locator('#v714PinInput').is_disabled();page.evaluate('window.failPinSave=false');page.locator('#v714PinInput').fill('1234');page.locator('#v714PinConsent').check();page.locator('#v714PinSave').click();page.wait_for_function("document.getElementById('v714PinMessage').textContent==='設定完成'");assert page.locator('#v714PinSettings').is_visible();assert page.locator('#v714PinSave').is_disabled();
 if os.getenv('V720_SCREENSHOTS'):page.locator('#v714PinSettings').screenshot(path=os.path.join(os.environ['V720_SCREENSHOTS'],'AudiConnect_V720_PinSaved.png'),animations='disabled')
 page.wait_for_function("mockResponse.accessDemoConfigured && !document.getElementById('v714PinSettings').open && !document.getElementById('v716PinBadge').hidden")
 assert page.locator('#v714PinInput').input_value()==''
 
 page.wait_for_function("!document.getElementById('v713LockCockpit').disabled")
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
 assert 'myAudi' in page.locator('#v713LockGuardResult').inner_text();assert page.locator('#v713LockGuard').inner_text()=='實車門鎖未支援'
 assert page.evaluate("calls.filter(x=>x.url.startsWith('/api/access/')).length")==2
 page.locator('#v709Home').click()
 # The two energy gauges are independent native navigation buttons.
 for id in ['vcBatteryCard','vcRangeCard']:
  page.locator('#'+id).click();assert page.locator('#batterycenter').is_visible();page.locator('#v709Home').click()
 assert page.locator('#vcBatteryLink').count()==0
 # Populate actual numerical fields and verify arcs, dates, stale handling and recovery text.
 def field(id,group,display,number):return dict(id=id,group=group,label=id,display=display,number=number,quality='ok',capturedAt=datetime.now(timezone.utc).isoformat())
 fields=[lock('已上鎖'),field('range','energy','357 km',357),field('charge_power','energy','0 kW',0),field('mileage','maintenance','1234 km',1234),field('inspection_days','maintenance','562 天',562),field('inspection_km','maintenance','6500 km',6500),field('climate_target','climate','23°C',23),field('climate_remaining','climate','15 分鐘',15),field('climate_mode','climate','自動',None)]
 page.evaluate("""f=>{mockResponse.snapshot.fields=f;mockResponse.status.recoveryRequired=true;mockResponse.status.observation.state='on';mockResponse.status.observation.capturedAt=new Date(Date.now()-2000).toISOString();mockResponse.accessPinConfigured=true;return update()}""",fields)
 assert not page.locator('#v712ResultCockpit').is_hidden() and not page.locator('#v712ApplyCockpit').is_disabled()
 assert page.locator('#v716ClimateRemaining').inner_text()=='15 分鐘'
 assert page.locator('#v716ClimateMode').inner_text()=='自動'
 assert page.locator('#v719ClimateModeIcon').get_attribute('data-icon')=='auto'
 assert page.locator('#v719ClimateStateIcon').get_attribute('data-icon')=='fan'
 assert page.locator('#v719ClimateStateIcon').get_attribute('data-tone')=='on'
 assert page.locator('#vcRangeCard').get_attribute('data-range-tone')=='ok'
 assert abs(float(page.locator('#vcRangeArc').get_attribute('stroke-dasharray').split()[0])-357/625*100)<.001
 assert '625 km' in page.locator('#vcRangeCard').inner_text()
 assert '原廠參考' not in page.locator('#vcRangeCard').inner_text()
 assert '預估行駛距離' in page.locator('#vcRangeCard').inner_text()
 assert page.locator('#vcRange').evaluate('(e)=>getComputedStyle(e).color')=='rgb(244, 247, 251)'
 assert page.locator('.v720-range-reference').evaluate('(e)=>getComputedStyle(e).color')=='rgb(105, 185, 236)'
 assert page.evaluate("!!(document.querySelector('.v717-dashboard').compareDocumentPosition(document.querySelector('.v720-secondary-grid')) & Node.DOCUMENT_POSITION_FOLLOWING)")
 for selector in ['#vcLockCard','#vcChargeCard','#vcCampCard']:
  assert page.locator('.v720-secondary-grid '+selector).count()==1
  assert page.locator(selector).bounding_box()['y'] >= page.locator('.v717-dashboard').bounding_box()['y'] + page.locator('.v717-dashboard').bounding_box()['height'] - 1

 assert '車款示意照片' not in page.locator('.vc-car').inner_text()
 assert '車輛影像' not in page.locator('.vc-car').inner_text()
 assert page.locator('.vc-car img').is_visible()
 for n,tone,percent in [(50,'low',8),(150,'warn',24),(700,'ok',100),(0,'low',0)]:
  page.evaluate("n=>{const f=mockResponse.snapshot.fields.find(x=>x.id==='range');f.number=n;f.display=n+' km';return update()}",n)
  assert page.locator('#vcRangeCard').get_attribute('data-range-tone')==tone
  assert float(page.locator('#vcRangeArc').get_attribute('stroke-dasharray').split()[0])==percent
 page.evaluate("const f=mockResponse.snapshot.fields.find(x=>x.id==='range');f.number=357;f.display='357 km';f.capturedAt='2020-01-01T00:00:00Z';update()")
 assert page.locator('#vcRangeCard').get_attribute('data-range-tone')=='stale'
 page.evaluate("mockResponse.snapshot.fields.find(x=>x.id==='range').quality='unrecognized';update()")
 assert page.locator('#vcRangeArc').get_attribute('visibility')=='hidden'
 page.evaluate("const r=mockResponse.snapshot.fields.find(x=>x.id==='range');r.quality='ok';r.capturedAt=new Date(Date.now()-1000).toISOString();update()")
 for mode,kind in [('舒適','fan'),('節能','eco'),('暖氣','heat'),('冷氣','snow'),('通風','wind'),('unknownCode','unknown'),('自動','auto')]:
  page.evaluate("mode=>{mockResponse.snapshot.fields.find(x=>x.id==='climate_mode').display=mode;return update()}",mode)
  assert page.locator('#v719ClimateModeIcon').get_attribute('data-icon')==kind

 assert page.locator('#v716RemainingArc').get_attribute('stroke-dasharray')=='50 100'
 assert page.locator('#v716MileageArc').get_attribute('stroke-dasharray').startswith('0 0 8.226')
 assert page.locator('#v716DaysScale').inner_text()=='0 – 730 天'
 assert page.locator('#v716KmArc').get_attribute('stroke-dasharray').startswith('0 8.226')
 assert 76<float(page.locator('#v716DaysArc').evaluate('(e)=>e.style.width').rstrip('%'))<78
 assert page.locator('#v716MileageScale').inner_text()=='15,000 km'
 assert page.locator('#v716ReportedArc').get_attribute('stroke-dasharray')=='0 0 50 100'
 assert page.locator('#v716TargetArc').get_attribute('stroke-dasharray').startswith('0 50 7.142')
 assert page.locator('#v716PinBadge').get_attribute('hidden') is None
 page.evaluate("mockResponse.status.recoveryRequired=false;update()")
 page.wait_for_function("!document.getElementById('v712ResultCockpit').hidden")
 page.evaluate("showMessage('')")
 if os.getenv('V720_SCREENSHOTS'):page.screenshot(path=os.path.join(os.environ['V720_SCREENSHOTS'],'AudiConnect_V720_Cockpit.png'),full_page=True)
 page.locator('#v706Plus').click();assert page.locator('#v70TempValue').text_content()==page.locator('#v706TempValue').text_content()
 assert page.locator('#vehicle').is_visible()
 assert page.locator('#v706CockpitClimate .v706-climate-link').inner_text()=='遠端空調控制'
 for a,other in [('Mileage','Km'),('Reported','Target')]:
  assert page.locator('#v716'+a+'Arc').get_attribute('d')==page.locator('#v716'+other+'Arc').get_attribute('d')
  assert page.locator('#v716'+a+'Marker').get_attribute('visibility')=='visible'
  assert page.locator('#v716'+other+'Marker').get_attribute('visibility')=='visible'
 # Test lower/equal/higher target, missing report, zero, and stale markers.
 page.evaluate("renderSharedSportGauge('v716Reported','v716Target',23,23,16,30)")
 assert page.locator('#v716TargetArc').get_attribute('visibility')=='hidden'
 assert page.locator('#v716ReportedMarker').get_attribute('transform')==page.locator('#v716TargetMarker').get_attribute('transform')
 page.evaluate("renderSharedSportGauge('v716Reported','v716Target',23,20,16,30,true,false)")
 assert page.locator('#v716TargetArc').get_attribute('stroke-dasharray').startswith('0 0 28.571')
 assert page.locator('#v716ReportedArc').get_attribute('stroke-dasharray').startswith('0 28.571')
 assert page.locator('#v716ReportedMarker').get_attribute('data-state')=='stale'
 page.evaluate("renderSharedSportGauge('v716Reported','v716Target',null,16,16,30)")
 assert page.locator('#v716ReportedMarker').get_attribute('visibility')=='hidden'
 assert page.locator('#v716TargetMarker').get_attribute('visibility')=='visible'
 assert page.locator('#v716TargetArc').get_attribute('visibility')=='hidden'
 page.evaluate('update()')
 # Heading, blank card area, readouts and keyboard navigate; control clicks do not.
 page.locator('#v706Minus').click();assert page.locator('#vehicle').is_visible()
 page.locator('#v706Temp').fill('25');assert page.locator('#vehicle').is_visible()
 page.locator('#v706CockpitState').click();assert page.locator('#climatecenter').is_visible();page.locator('#v709Home').click()
 page.locator('#v706CockpitClimate').click(position={'x':4,'y':4});assert page.locator('#climatecenter').is_visible();page.locator('#v709Home').click()
 page.locator('.v718-climate-heading').focus();page.keyboard.press('Enter');assert page.locator('#climatecenter').is_visible();page.locator('#v709Home').click()

 page.evaluate("mockResponse.snapshot.fields.find(x=>x.id==='mileage').number=98765;mockResponse.snapshot.fields.find(x=>x.id==='inspection_km').number=-20;mockResponse.snapshot.fields.find(x=>x.id==='inspection_days').number=-2;update()")
 page.wait_for_function("document.getElementById('v716MileageScale').textContent==='100,000 km'")
 assert page.locator('#scServiceKm').inner_text()=='已逾 20 km'
 assert page.locator('#scServiceDays').inner_text()=='已逾 2 天'
 assert page.locator('#v716DaysArc').evaluate('(e)=>e.style.width')=='0%'
 page.evaluate("mockResponse.snapshot.fields=mockResponse.snapshot.fields.filter(x=>x.id!=='inspection_days');update()")
 page.wait_for_function("document.getElementById('v716Days').dataset.state==='unknown'")
 assert page.locator('#v716DaysArc').evaluate('(e)=>e.style.width')=='0%'
 
 for width in [1536,1024,768,390,320]:
  page.set_viewport_size({'width':width,'height':960});assert page.locator('#v713LockCockpit').is_visible();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
 for theme in ['rssport','cockpit','dark','white','racing']:
  page.evaluate('(theme)=>document.documentElement.dataset.theme=theme',theme)
  for width in [1536,390,320]:
   page.set_viewport_size({'width':width,'height':960});assert page.locator('#vcServiceCard').is_visible();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(theme,width)
 assert not errors,errors
 b.close()
print('PASS V7.2.1: gauges, battery links, independent temperature operation during recovery, auto close PIN, explicit live read-only; setup once, two direct commands without modal or PIN, remove, live/stale/drive/camper/recovery guard, 5 widths; mock only.')
