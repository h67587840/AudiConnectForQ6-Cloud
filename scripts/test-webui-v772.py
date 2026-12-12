"""V7.7.2 UI tests using mocked API and callback events. No real Audi login or vehicle commands."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, json
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,accessPinConfigured=False,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=False,blocked=False,displayName='example@example.test'),snapshot=dict(savedAt=now,complete=True,fields=[]))
vin='WAUZZZAA0TA000001';calls=[];errors=[];reject_pin=True
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':1000},service_workers='block');page.on('pageerror',lambda e:errors.append(str(e)))
 # Browser policy blocks actual navigation in the execution environment. Use mocked fetch
 # plus a synthetic, same-origin callback location. This tests UI state transitions, not OAuth transport.
 page.route('**/*',lambda r:r.abort())
 import re
 page.set_content('<base href="http://localhost:8080/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css','dashboard-v764.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockVin='WAUZZZAA0TA000001';window.rejectPin=true;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({url,body:body?.pin?{confirmed:body.confirmed}:body});let data=[],code=200;
 if(url==='/api/status')data=mockResponse;
 else if(url==='/api/vehicle/identity')data={vin:mockVin};
 else if(url==='/api/vehicle/change'){mockVin=body.vin;data={changed:true,vehicleConfigured:true};}
 else if(url==='/api/vehicle/configure'){mockVin=body.vin;mockResponse.status.vehicleConfigured=true;data={vehicleConfigured:true};}
 else if(url==='/audi/callback/inline'){mockResponse.auth.hasTokens=true;data={authenticated:true};}
 else if(url==='/api/access-settings/save'){if(rejectPin){code=409;data={error:'operation_failed'};rejectPin=false;}else{mockResponse.accessPinConfigured=true;data={configured:true};}}
 else if(url==='/api/account/logout'){mockResponse.auth.hasTokens=false;mockResponse.accessPinConfigured=false;data={loggedOut:true};}
 else if(url==='/api/access-settings/status')data={configured:mockResponse.accessPinConfigured,canSave:true,simulation:false,liveWrite:true};
 else if(url==='/api/vehicle/read')data={id:body.requestId,command:'read',state:'running'};
 else if(url.startsWith('/api/operations/'))data={id:url.split('/').pop(),command:'read',state:'running'};
 return {ok:code===200,status:code,json:async()=>structuredClone(data)};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js','insights.js','dashboard-v764.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace("location.hostname!=='localhost'","false").replace('url.origin!==location.origin',"url.origin!=='http://localhost:8080'").replace("frame.addEventListener('load',async()=>","frame.addEventListener('mock-login-load',async()=>").replace("frame.addEventListener('load',()=>","frame.addEventListener('mock-logout-load',()=>")
  page.add_script_tag(content=code)
 page.wait_for_function("document.getElementById('account').open && document.getElementById('vin').value==='WAUZZZAA0TA000001'")
 assert page.locator('#v769ChangeVin').is_hidden() and page.locator('#v769PinOpen').is_hidden() and page.locator('#vinHint').is_hidden() and page.locator('#vinStatus').is_hidden()
 assert page.locator('#vin').is_editable() and page.locator('main').is_hidden()
 page.locator('#vin').fill('INVALID');page.locator('#login').click();assert '17 碼' in page.locator('#accountMessage').inner_text()
 page.locator('#vin').fill('WAUZZZAA0TA000002')
 page.once('dialog',lambda d:d.dismiss());page.locator('#login').click();page.wait_for_function("!v772LoginBusy");assert page.evaluate("calls.filter(x=>x.url==='/api/vehicle/change').length")==0
 page.once('dialog',lambda d:d.accept());page.locator('#login').click()
 page.wait_for_function("document.getElementById('v772OfficialLoginFrame')!==null")
 assert page.locator('#v772OfficialLoginFrame').get_attribute('src')=='/audi/start'
 page.evaluate("const f=document.getElementById('v772OfficialLoginFrame');Object.defineProperty(f,'contentWindow',{value:{location:{href:'http://localhost:8080/myaudi-callback?code=mock&state=mock'}}});f.dispatchEvent(new Event('mock-login-load'))")
 page.wait_for_function("document.getElementById('v772PinDialog').open")
 assert page.evaluate('mockVin')=='WAUZZZAA0TA000002' and page.locator('main').is_hidden() and not page.evaluate('accountReady()')
 assert page.evaluate("calls.filter(x=>x.url==='/audi/callback/inline').length")==1
 assert page.locator('#v772PinSave').is_disabled()
 page.keyboard.press('Escape');assert page.locator('#v772PinDialog').is_visible()
 page.locator('#v772PinInput').fill('1234');assert page.locator('#v772PinSave').is_disabled()
 page.locator('#v772PinConsent').check();page.locator('#v772PinSave').click();page.wait_for_function("!v772PinBusy && document.getElementById('v772PinMessage').textContent.includes('失敗')")
 assert page.locator('#v772PinDialog').is_visible() and page.locator('main').is_hidden()
 # Stop automatic read in this test to isolate read dialog timer and geometry.
 page.evaluate('maybeAutoRead=()=>{}')
 page.locator('#v772PinInput').fill('1234');page.locator('#v772PinSave').click();page.wait_for_function('accountReady() && !document.getElementById("v772PinDialog").open')
 assert page.locator('main').is_visible()
 # Exact outer-width parity on large viewport; preserve mobile width.
 for width in [1536,1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  sizes=[]
  for theme in ['dark','white','rssport']:
   page.evaluate('(theme)=>audiSelectTheme(theme)',theme);sizes.append(page.locator('main').bounding_box()['width'])
  assert max(sizes)-min(sizes)<=1,(width,sizes)
 # Verify the successful read dialog has no metadata or countdown, closes at 3 seconds.
 page.evaluate("readTracking={id:'mock',started:Date.now(),phase:'success',title:'車況讀取完成',detail:'完成'};openReadProgress();scheduleReadAutoClose(readTracking)")
 assert page.locator('#readProgressElapsed').is_hidden() and page.locator('#readProgressId').is_hidden()
 assert page.locator('#readProgressDone').inner_text()=='完成'
 page.wait_for_timeout(1800);assert page.locator('#readProgress').is_visible()
 page.wait_for_function("!document.getElementById('readProgress').open",timeout=2500)
 page.set_viewport_size({'width':1536,'height':1000})
 page.evaluate("document.getElementById('accountAction').click()")
 page.locator('#v764LogoutConfirm').click();page.wait_for_function("document.getElementById('v770OfficialLogoutFrame')!==null")
 assert page.locator('#v770OfficialLogoutFrame').evaluate('(e)=>getComputedStyle(e.parentElement).opacity')=='0'
 page.evaluate("document.getElementById('v770OfficialLogoutFrame').dispatchEvent(new Event('mock-logout-load'))")
 page.wait_for_function("!document.getElementById('v764Logout').open && document.getElementById('account').open",timeout=6000)
 assert page.locator('main').is_hidden() and len(b.contexts[0].pages)==1
 assert not errors,errors
 print('V7.7.2 PASS: editable VIN + destructive change confirmation; inline OAuth callback mock; mandatory PIN success/failure; width parity at 5 sizes; hidden read metadata and 3s closure; invisible logout frame; no popup.')
 b.close()
