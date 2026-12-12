"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=False,blocked=False,displayName="example@example.test"),snapshot=dict(savedAt=now,complete=True,fields=[]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':1000},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);f=root/u.path.lstrip('/')
  if u.hostname=='local.test' and f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css','dashboard-v764.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body,method:opts?.method||'GET'});if(url==='/api/vehicle/identity')return {ok:true,json:async()=>({vin:'WAUZZZAA0TA000001'})};if(url==='/api/vehicle/change')return {ok:true,json:async()=>({changed:false,vehicleConfigured:true})};if(url==='/api/access-settings/status')return {ok:true,json:async()=>({configured:false,canSave:true,simulation:false,liveWrite:true})};if(url==='/api/account/logout'){mockResponse.auth.hasTokens=false;return {ok:true,json:async()=>({loggedOut:true})};}if(url==='/api/status')return {ok:true,json:async()=>structuredClone(mockResponse)};if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>structuredClone(mockOp)};if(['/api/vehicle/start','/api/vehicle/stop'].includes(url)&&opts?.method==='POST'){const action=url.split('/').pop();mockOp={id:body.requestId,command:action,state:'running'};mockResponse.status.busy=true;mockResponse.status.operationId=mockOp.id;mockResponse.status.climateCommand={command:action,result:'submitting',cloudState:'not_checked'};if(action==='start')mockResponse.status.temperatureCommand={result:'reading',targetC:body.targetTemperatureC};return {ok:true,json:async()=>structuredClone(mockOp)};}return {ok:true,json:async()=>[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js','insights.js','dashboard-v764.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('function maybeAutoRead(){','function maybeAutoRead(){return;') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.wait_for_function("status!==null && document.getElementById('account').open")
 assert page.locator('#accountTitle').inner_text()=='登入 Audi'
 assert page.locator('#accountClose').is_hidden() and page.locator('#smart').is_hidden()
 assert page.locator('#login').is_visible() and page.locator('main').is_hidden()
 page.wait_for_function("document.getElementById('vin').value==='WAUZZZAA0TA000001'")
 page.evaluate("mockResponse.auth.hasTokens=true;update()")
 page.wait_for_function("accountReady()&&!document.getElementById('account').open")
 assert page.locator('main').is_visible() and page.locator('#smart').is_hidden()
 assert page.locator('html').get_attribute('data-theme')=='rssport'
 page.evaluate("document.getElementById('v769AccountSettings').click()")
 assert page.locator('#account').is_visible() and page.locator('#v769ChangeVin').is_visible()
 page.wait_for_function("document.getElementById('vin').value==='WAUZZZAA0TA000001'")
 page.locator('#v769ChangeVin').click()
 assert page.locator('#v769VinDialog').is_visible() and page.locator('#v769VinSave').is_disabled()
 page.locator('#v769VinConfirm').check();page.locator('#v769Vin').fill('invalid');assert page.locator('#v769VinSave').is_disabled()
 page.locator('#v769Vin').fill('WAUZZZAA0TA000001');page.locator('#v769VinSave').click()
 page.wait_for_function("document.getElementById('v769VinMessage').textContent.includes('原有資料已保留')")
 assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/change').length") == 1
 page.locator('#v769VinClose').click();page.locator('#v769PinOpen').click()
 page.wait_for_function("document.getElementById('v714PinSettings').open&&!document.getElementById('v714PinInput').disabled")
 assert page.locator('#v714PinInput').get_attribute('type')=='password'
 page.locator('#v714PinClose').click();page.locator('#accountClose').click()
 page.evaluate("window.popupClosed=0;window.popupUrl='';window.open=()=>({closed:false,opener:null,location:{replace(u){window.popupUrl=u;}},close(){this.closed=true;window.popupClosed++;}})")
 page.evaluate("document.getElementById('accountAction').click()")
 page.locator('#v764LogoutConfirm').click()
 page.wait_for_function("window.popupUrl==='https://group.identity.vwgroup.io/v2/logout?federated'")
 page.wait_for_function("window.popupClosed>0",timeout=15000)
 page.wait_for_function("!document.getElementById('v764Logout').open && document.getElementById('account').open",timeout=6000)
 assert page.locator('#login').is_visible() and page.locator('main').is_hidden()
 assert page.evaluate("calls.filter(x=>x.url==='/api/account/logout').length")==1
 # blocked popup must leave manual recovery, never claim verified logout
 page.evaluate("mockResponse.auth.hasTokens=true;update()")
 page.wait_for_function("accountReady()&&!document.getElementById('account').open")
 page.evaluate("window.open=()=>null;document.getElementById('accountAction').click()")
 page.locator('#v764LogoutConfirm').click()
 page.wait_for_function("!document.getElementById('v764LogoutOpen').hidden")
 assert page.locator('#v764LogoutOpen').is_visible()
 page.locator('#v764LogoutDone').click();assert page.locator('#account').is_visible()
 assert not errors,errors
 print('V7.6.9 login, account, VIN validation, PIN dialog, timed logout, blocked popup and hidden smart passed')
 b.close()
