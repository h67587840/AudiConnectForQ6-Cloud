"""Offline mocked browser test, no Audi connection or control."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
response=dict(accessDemoConfigured=False,accessPinConfigured=True,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now,remainingMinutes=0),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False,displayName="example@example.test"),snapshot=dict(savedAt=now,complete=True,fields=[]))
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
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js','insights.js','dashboard-v764.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('function maybeAutoRead(){','function maybeAutoRead(){return;') # Isolate climate regression; startup tested separately.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("accountReady()")
 assert page.locator('#auth').inner_text()=='e，歡迎回來'
 assert page.locator('#message').is_hidden() and page.locator('#v70Settings').is_hidden()
 assert page.locator('#v70Read + #camp3Night').count()==1
 for panel in ['vehicle','guard','batterycenter','camper','climatecenter','trips','parking','diagnostics','health','charges','history']:
  page.evaluate("id=>document.getElementById('tab-'+id).click()",panel);page.wait_for_timeout(100)
  assert page.locator('#camp3Night').is_visible(),panel
  if panel in ['trips','charges','diagnostics']:
   assert page.locator('#'+panel+' .v764-fold-toggle').count()==0,panel
   assert page.locator('#'+panel+' details:not([open])').count()==0,panel
   assert page.locator('#'+panel+' details > summary:visible').count()==0,panel
  if panel=='health':
   page.wait_for_function("document.querySelectorAll('#healthCards .v764-fold-toggle').length===6")
   for label in ['距下次保養','距保養里程','累計里程','服務能力紀錄']:
    card=page.locator('#healthCards .insight-card').filter(has=page.locator('small',has_text=label)).first
    assert card.locator('.v764-fold-toggle').get_attribute('aria-expanded')=='true',label
 page.locator('#camp3Night').click();assert page.locator('html').evaluate("e=>e.classList.contains('sc-night')")
 page.evaluate("document.getElementById('tab-camper').click();mockResponse.status.observation.state='on';update()")
 page.wait_for_function("document.getElementById('v764CampClimate').textContent==='運作中'")
 assert page.locator('#camp3Night').get_attribute('aria-pressed')=='true'
 page.locator('#camp3Night').click();assert not page.locator('html').evaluate("e=>e.classList.contains('sc-night')")
 assert page.locator('.v766-climate-fan').evaluate("e=>getComputedStyle(e).animationName")=='v766FanSpin'
 page.evaluate("mockResponse.status.observation.state='off';update()")
 page.wait_for_function("document.getElementById('v764CampClimate').textContent==='已關閉'")
 assert page.locator('.v766-climate-fan').evaluate("e=>getComputedStyle(e).animationName")=='none'
 assert not errors,errors
 print('V7.6.6 targeted browser checks passed')
 b.close()
