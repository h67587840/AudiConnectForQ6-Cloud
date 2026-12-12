"""Offline browser tests; all API requests intercepted, no vehicle contact."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
import mimetypes, re, os
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=5)).isoformat()
def field(value,stamp=now):return dict(id='climate_target',group='climate',label='空調設定溫度',display=f'{value:g}°C',number=value,quality='ok',capturedAt=stamp)
response=dict(csrf='test',status=dict(mode='simulation',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=False,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[field(23)]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':960},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);path=u.path
  if u.hostname!='local.test':r.abort();return
  f=root/path.lstrip('/') if path!='/' else root/'index.html'
  if f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.fulfill(status=404,body='')
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.mockOp=null;window.fetch=async(url,opts)=>{const body=opts?.body?JSON.parse(opts.body):null;calls.push({method:opts?.method||'GET',url,body});if(url==='/api/vehicle/temperature'&&opts?.method==='POST'){mockOp={id:body.requestId,command:'temperature',state:'running'};mockResponse.status.busy=true;mockResponse.status.temperatureCommand={targetC:body.targetTemperatureC,result:'confirming',httpStatus:202,polls:1};return {ok:true,json:async()=>mockOp};}return {ok:true,json:async()=>url==='/api/status'?mockResponse:url.startsWith('/api/operations/')?mockOp:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("!document.getElementById('v712ApplyCockpit').disabled")
 assert page.locator('#v706CockpitReported').inner_text()=='23°C'
 page.evaluate("mockResponse.status.mode='live';mockResponse.auth={hasTokens:true,blocked:false};mockResponse.status.recoveryRequired=true;update()")
 page.wait_for_function("!document.getElementById('v712ApplyCockpit').disabled")
 page.locator('#v712ApplyCockpit').click();assert '不會解除空調復原保護' in page.locator('#climateConfirmBody').inner_text();page.locator('#climateConfirmCancel').click()
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 page.locator('#v706Plus').click();assert page.locator('#v70TempValue').text_content()=='24.5°C'
 page.locator('#v712ApplyCockpit').click();assert page.locator('#climateConfirmModal').is_visible();assert '24.5°C' in page.locator('#climateConfirmBody').inner_text();assert page.locator('#climateConfirmSubmit').inner_text()=='套用溫度';page.locator('#climateConfirmCancel').click()
 assert page.evaluate("calls.filter(x=>x.method==='POST').length")==0
 page.locator('#v712ApplyCockpit').click();page.locator('#climateConfirmSubmit').click()
 page.wait_for_function("document.getElementById('v712ResultCockpit').textContent.includes('等待車端確認')")
 posts=page.evaluate("calls.filter(x=>x.method==='POST')");assert len(posts)==1 and posts[0]['url']=='/api/vehicle/temperature' and posts[0]['body']['targetTemperatureC']==24.5
 assert page.locator('#v706CockpitReported').inner_text()=='23°C' and page.locator('#v712ApplyCockpit').is_disabled()
 page.locator('#v706CockpitClimate .v706-climate-link').click();assert page.locator('#v712ApplyCenter').is_disabled() and page.locator('#v70TempReported').inner_text()=='23°C'
 stamp=datetime.now(timezone.utc).isoformat()
 page.evaluate('''f=>{mockResponse.status.busy=false;Object.assign(mockResponse.status.temperatureCommand,{result:'vehicle_confirmed',reported:f});mockOp.state='succeeded';return update();}''',field(24.5,stamp))
 page.wait_for_function("document.getElementById('v70TempReported').textContent==='24.5°C' && !document.getElementById('v712ApplyCenter').disabled")
 assert '溫度設定成功' in page.locator('#v712ResultCenter').inner_text()
 assert page.evaluate('mockResponse.status.recoveryRequired')
 page.evaluate("mockResponse.status.mode='simulation';mockResponse.status.recoveryRequired=false;mockResponse.auth={hasTokens:false,blocked:false};update()")
 if os.getenv('V712_SCREENSHOTS'):page.screenshot(path=os.path.join(os.environ['V712_SCREENSHOTS'],'AudiConnect_V712_Climate.png'),full_page=True)
 page.locator('#v70Minus').click();page.locator('#v712ApplyCenter').click();page.locator('#climateConfirmSubmit').click();page.wait_for_function("document.getElementById('v712ResultCenter').textContent.includes('等待車端確認')")
 page.evaluate("mockResponse.status.busy=false;Object.assign(mockResponse.status.temperatureCommand,{result:'unconfirmed',httpStatus:200});mockOp.state='outcome_unknown';mockOp.error='temperature_unconfirmed';update()")
 page.wait_for_function("document.getElementById('v712ResultCenter').textContent.includes('尚未確認')")
 assert page.locator('#v712ResultCenter').get_attribute('data-state')=='unknown'
 # New manual read is allowed; a rejection is not success.
 page.evaluate("mockResponse.status.temperatureCommand={targetC:24,result:'failed',httpStatus:403,audiCode:'403',error:'request_rejected'};update()")
 page.wait_for_function("document.getElementById('v712ResultCenter').textContent.includes('HTTP 403')")
 assert page.locator('#v712ResultCenter').get_attribute('data-state')=='error'
 for mode in ['camper','running','disabled','logout']:
  page.evaluate('''mode=>{const s=mockResponse.status;s.camper.active=mode==='camper';s.recoveryRequired=mode==='recovery';s.observation.driveState=mode==='running'?'on':'off';s.controlsEnabled=mode!=='disabled';s.mode=mode==='logout'?'live':'simulation';return update();}''',mode)
  page.wait_for_function("document.getElementById('v712ApplyCenter').disabled")
 page.evaluate("mockResponse.status.mode='simulation';mockResponse.status.controlsEnabled=true;mockResponse.status.temperatureCommand=null;update()")
 page.wait_for_function("!document.getElementById('v712ApplyCenter').disabled")
 page.locator('#v709Home').click()
 if os.getenv('V712_SCREENSHOTS'):page.screenshot(path=os.path.join(os.environ['V712_SCREENSHOTS'],'AudiConnect_V712_Cockpit.png'),full_page=True)
 for width in [1536,1024,768,390,320]:
  page.set_viewport_size({'width':width,'height':960});assert page.locator('#v712ApplyCockpit').is_visible();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
 assert len(page.evaluate("calls.filter(x=>x.method==='POST' && x.url!=='/api/vehicle/identity')"))==2
 assert not errors,errors
 b.close()
print('PASS V7.2.1: shared temperature slider, modal cancel, exact POST payload, no optimistic success, busy lock, confirmation, uncertain and rejected results, independent recovery write, camper/drive/readonly/logout guard, 5 viewport widths; no live requests.')
