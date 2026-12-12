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
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css','dashboard-v764.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/account/logout'){mockResponse.auth.hasTokens=false;return {ok:true,json:async()=>({loggedOut:true})};}if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(['/api/vehicle/start','/api/vehicle/stop'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;mockResponse.status.climateCommand={command:action,result:'submitting',cloudState:'not_checked'};if(action==='start')mockResponse.status.temperatureCommand={result:'reading',targetC:body.targetTemperatureC};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js','dashboard-v764.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('let autoReadReady=false','let autoReadReady=true') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()&&!document.getElementById('v706Climate').disabled")

 page.evaluate("update()")
 page.wait_for_function("document.getElementById('v764GuardLabel').textContent==='哨兵啟動'",timeout=5000)
 assert page.locator('#v764GuardLabel').inner_text()=='哨兵啟動'
 if os.getenv('V765_LEGACY_SCREENSHOTS'): page.screenshot(path='/mnt/data/AudiConnect_V764_Cockpit.png',full_page=True,animations='disabled')
 assert page.locator('#v709Home').is_hidden()
 page.evaluate("showMessage('車況讀取完成');document.getElementById('tab-guard').click()")
 assert page.locator('#v709Home').is_visible() and page.locator('#tabFeedback').is_hidden()
 assert page.locator('#v713LockGuardState').is_hidden()
 page.wait_for_timeout(250)
 assert page.locator('#guard .v713-lock-guard > .v764-fold-toggle').get_attribute('aria-expanded')=='true'
 assert page.locator('#guard .guard-monitor article > .v764-fold-toggle').get_attribute('aria-expanded')=='true'
 assert page.locator('#guard .guard-vehicle > .v764-fold-toggle').get_attribute('aria-expanded')=='true'
 if os.getenv('V765_LEGACY_SCREENSHOTS'): page.screenshot(path='/mnt/data/AudiConnect_V764_Guard.png',full_page=True,animations='disabled')
 group=page.locator('#guard .v713-lock-guard')
 page.wait_for_timeout(200);group.locator(':scope > .v764-fold-toggle').click();assert group.evaluate("e=>e.classList.contains('v764-folded')")
 page.evaluate("mockResponse.snapshot.savedAt=new Date().toISOString();update()");page.wait_for_timeout(300)
 assert group.evaluate("e=>e.classList.contains('v764-folded')");group.locator(':scope > .v764-fold-toggle').click()
 page.locator('#v3Disarm').click();page.evaluate('update()');page.wait_for_timeout(200)
 assert page.locator('#v764GuardLabel').inner_text()=='哨兵關閉'
 page.locator('#v3Arm').click(); assert page.locator('#v764GuardLabel').inner_text()=='哨兵啟動'
 page.evaluate("document.getElementById('tab-batterycenter').click()")
 page.wait_for_timeout(300)
 assert page.locator('#energy > .v764-fold-toggle').get_attribute('aria-expanded')=='true'
 assert page.locator('#batteryHealth726 > .v764-fold-toggle').get_attribute('aria-expanded')=='true'
 assert page.locator('#energyCost > .v764-fold-toggle').get_attribute('aria-expanded')=='false'
 assert page.locator('#bhValue').text_content()=='100%' and '非量測' in page.locator('#bhSource').text_content()
 page.evaluate("mockResponse.snapshot.fields=[{id:'charging',quality:'ok',display:'充電中',capturedAt:mockResponse.snapshot.savedAt,group:'energy'},{id:'charge_type',quality:'ok',display:'交流 AC',capturedAt:mockResponse.snapshot.savedAt,group:'energy'},{id:'charge_remaining',quality:'ok',display:'395 分鐘',number:395,capturedAt:mockResponse.snapshot.savedAt,group:'energy'}];update()")
 page.wait_for_function("document.getElementById('v764EnergyType').textContent==='AC'")
 assert page.locator('#v45Remaining').inner_text()=='6 小時 35 分鐘'
 assert page.locator('#v3SocGauge').evaluate("e=>e.parentElement.dataset.charging")=='true'
 page.evaluate("document.getElementById('tab-camper').click()")
 page.wait_for_timeout(250)
 assert page.locator('#camp52Standby > .v764-fold-toggle').get_attribute('aria-expanded')=='true'
 assert page.locator('.v738-camp-actions').is_hidden()
 assert page.locator('#camp54LoadCard').evaluate("e=>e.tagName==='DIV'&&!e.querySelector('.camp54-load-link')&&!e.hasAttribute('aria-expanded')")
 page.locator('#camp54LoadCard').click();assert page.locator('#v764CampSettingsDialog').is_hidden() and page.locator('#v751CampModal').is_hidden()
 assert page.locator('#v70Read + #camp3Night').count()==1
 assert page.locator('#camp3Night').inner_text()==''
 page.locator('#camp3Night').click();assert page.locator('html').evaluate("e=>e.classList.contains('sc-night')")
 page.locator('#camp3Night').click();assert not page.locator('html').evaluate("e=>e.classList.contains('sc-night')")
 assert page.locator('.v765-climate-status + #camp52GoSettings + #v765CampClimateNav').count()==1
 assert page.locator('#camp52GoSettings').inner_text()=='啟動'
 page.locator('#camp52GoSettings').click();assert page.locator('#v751CampModal').is_visible()
 assert page.locator('#v751CampEnable').is_disabled()
 page.locator('#v751CampClose').click()
 page.evaluate("mockResponse.status.camper.active=true;mockResponse.status.camper.phase='running';mockResponse.status.camper.cycles=1;mockResponse.status.observation.state='on';update()")
 page.wait_for_function("document.getElementById('camp52GoSettings').innerText==='設定'")
 assert page.locator('.v765-climate-status').get_attribute('data-state')=='on'
 page.locator('#camp52GoSettings').click();assert page.locator('#v764CampSettingsDialog').is_visible()
 assert page.locator('#camperStop').is_visible() and not page.locator('#camperStop').is_disabled()
 assert page.locator('#camperUpdate').is_visible()
 page.locator('#v764CampSettingsClose').click()
 page.evaluate("mockResponse.status.camper.active=false;mockResponse.status.camper.phase='idle';mockResponse.status.camper.cycles=0;mockResponse.status.observation.state='off';update()")
 page.wait_for_function("document.getElementById('camp52GoSettings').innerText==='啟動'")
 if os.getenv('V765_SCREENSHOTS'): page.screenshot(path='/mnt/data/AudiConnect_V765_Camping.png',full_page=True,animations='disabled')
 page.locator('#v765CampClimateNav').click();assert page.locator('#climatecenter').is_visible() and page.locator('#camp3Night').is_hidden()
 page.evaluate("document.getElementById('tab-climatecenter').click()")
 assert page.locator('.v764-climate-tools #v732Send').is_visible()
 page.locator('#v764ClimateCamp').click(); assert page.locator('#v751CampModal').is_visible();page.locator('#v751CampClose').click()
 page.evaluate("document.getElementById('tab-vehicle').click()")
 page.wait_for_timeout(250)
 page.wait_for_timeout(200)
 assert page.locator('#vehicle .v764-fold-toggle').count()==0
 assert page.locator('.v764-foldable .v764-foldable').count()==0
 assert page.locator('#camper .camp3-hero #camp52GoSettings').count()==1
 assert page.locator('#camper .camp3-hero #camp3Night').count()==0
 assert page.locator('#camp52Standby.v764-standby-card').count()==1
 assert page.evaluate("document.getElementById('camper').children[1].id")=='camp52Standby'
 assert page.locator('#vcRangeCard').inner_text().find('預估距離')>=0
 assert page.locator('#v764Version').inner_text()=='v7.6.5'
 assert page.locator('#account .account-details').is_hidden()
 page.evaluate("""()=>{window.popupStub={closed:false,opener:{},location:{replace:u=>window.officialUrl=u},close(){this.closed=true}};window.open=()=>popupStub;}""")
 page.evaluate("document.getElementById('accountAction').click()")
 assert page.locator('#v764Logout').is_visible()
 page.locator('#v764LogoutCancel').click();assert page.locator('#v764Logout').is_hidden()
 page.evaluate("document.getElementById('accountAction').click()")
 page.locator('#v764LogoutConfirm').click()
 page.wait_for_function("window.officialUrl==='https://group.identity.vwgroup.io/v2/logout?federated'")
 assert page.evaluate("calls.filter(c=>c.url==='/api/account/logout').length") == 1
 page.locator('#v764LogoutDone').click();assert page.locator('#v764Logout').is_hidden()
 page.evaluate("mockResponse.auth.hasTokens=true;update()")
 page.wait_for_function("accountReady()")
 # Popup blocked: local logout remains completed, open-again action appears.
 page.evaluate("window.open=()=>null;document.getElementById('accountAction').click()")
 page.locator('#v764LogoutConfirm').click();page.wait_for_function("!document.getElementById('v764LogoutOpen').hidden")
 assert page.locator('#v764LogoutOpen').is_visible()
 assert page.evaluate("calls.filter(c=>c.url==='/api/account/logout').length")==2
 page.locator('#v764LogoutDone').click();page.evaluate("mockResponse.auth.hasTokens=true;update()");page.wait_for_function("accountReady()")
 if page.locator('#account').is_visible(): page.locator('#accountClose').click()
 for width in [1536,768,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  for panel in ['vehicle','guard','batterycenter','camper','climatecenter','trips','parking','diagnostics','health','charges','history']:
   page.evaluate("id=>document.getElementById('tab-'+id).click()",panel);page.wait_for_timeout(100)
   assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+2'),(panel,width,page.evaluate('document.documentElement.scrollWidth'))
 assert not errors, errors
 print('V765 dashboard checks passed')
 b.close()
