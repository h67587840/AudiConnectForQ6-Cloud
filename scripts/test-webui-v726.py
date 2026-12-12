"""Browser-only test with mocked local API. Never connects to Audi."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
from urllib.parse import urlparse
import mimetypes, os, re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=datetime.now(timezone.utc).isoformat()
response=dict(accessDemoConfigured=False,csrf='test',status=dict(mode='live',lockControlMode='cariad',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1440,'height':1100},service_workers='block');errors=[];calls=[];page.on('pageerror',lambda e:errors.append(str(e)))
 view=dict(referenceKwh=94.9,latestProbe=None,latestOem=None,estimatedSoh=None,estimatedCapacity=None,sampleCount=0,history=[])
 result={'mode':'failed'}
 def mock_api(path,method,body):
  calls.append((path,method))
  if path=='/api/status':return response
  if path=='/api/battery/health/probe':
   assert method=='POST' and body=={'confirmed':True}
   if result['mode']=='failed':view['latestProbe']=dict(at=now,httpStatus=207,audiCode=4112,result='not_available',sample=None)
   else:
    sample=dict(source='oem',observedAt=now,capturedAt=now,sohPct=98.5,capacityKwh=93.5)
    view['latestProbe']=dict(at=now,httpStatus=200,audiCode=None,result='returned',sample=sample);view['latestOem']=sample;view['history'].insert(0,sample)
   return view
  if path=='/api/battery/health/estimate':
   assert body==dict(startSoc=80,endSoc=30,netEnergyKwh=46.5,confirmed=True)
   sample=dict(source='estimate',observedAt=now,capturedAt=None,sohPct=93/94.9*100,capacityKwh=93)
   view.update(estimatedSoh=sample['sohPct'],estimatedCapacity=93,sampleCount=1);view['history'].append(sample);return view
  if path=='/api/battery/health':return view
  return []
 page.expose_function('mockApi',mock_api)
 def route(r):
  u=urlparse(r.request.url);f=root/u.path.lstrip('/')
  if u.hostname=='local.test' and f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css','battery-health.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate("""()=>{window.fetch=async(url,opts)=>{const x=await mockApi(url,opts?.method||'GET',opts?.body?JSON.parse(opts.body):null);return {ok:true,json:async()=>x}};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}""")
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js','remote-access.js','battery-health.js']:
  code=(root/name).read_text()
  if name=='app.js':code=code.replace('let autoReadReady=false','let autoReadReady=true') # Startup auto-read covered by V731 access regression.
  page.add_script_tag(content=code)
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("typeof accountReady==='function' && accountReady()")
 page.evaluate("document.getElementById('tab-batterycenter').click()")
 page.locator('#bhProbe').wait_for(state='visible');page.wait_for_function("!document.getElementById('bhProbe').disabled")
 assert page.locator('#bhValue').text_content()=='—';assert not any('/probe' in x[0] for x in calls)
 page.locator('#bhProbe').click();page.wait_for_function("document.getElementById('bhProbeStatus').textContent.includes('4112')")
 assert page.locator('#bhValue').text_content()=='—'
 page.locator('.bh-estimator summary').click();page.locator('#bhStart').fill('80');page.locator('#bhEnd').fill('70');page.locator('#bhEnergy').fill('46.5');page.locator('#bhConsent').check();assert page.locator('#bhSave').is_disabled()
 page.locator('#bhEnd').fill('30');page.wait_for_function("!document.getElementById('bhSave').disabled");page.locator('#bhSave').click();page.wait_for_function("document.getElementById('bhSource').textContent.includes('估算')");assert page.locator('#bhValue').text_content()=='98.0%';assert page.locator('#bhOem').inner_text()=='—'
 result['mode']='success';page.locator('#bhProbe').click();page.wait_for_function("document.getElementById('bhValue').textContent==='98.5%'")
 assert page.locator('#bhEstimate').inner_text()=='98.0 %';assert page.locator('#bhHistory tr').count()==2;assert page.locator('#bhChart circle').count()==2
 page.locator('.bh-estimator summary').click()
 for theme in ['rssport','cockpit','dark','white','racing']:
  page.evaluate('theme=>document.documentElement.dataset.theme=theme',theme)
  for width in [1440,390,320]:
   page.set_viewport_size({'width':width,'height':1100});assert page.locator('#batteryHealth726').evaluate('e=>e.scrollWidth<=e.clientWidth+2'),(theme,width)
 page.set_viewport_size({'width':1440,'height':1100});page.evaluate("document.documentElement.dataset.theme='rssport'");page.locator('#batteryHealth726').scroll_into_view_if_needed()
 if os.getenv('V726_SCREENSHOT'):page.locator('#batteryHealth726').screenshot(path=os.environ['V726_SCREENSHOT'],animations='disabled')
 assert not errors,errors
 response['auth']['hasTokens']=False;page.evaluate('update()');page.wait_for_function("document.getElementById('bhValue').textContent==='—' && document.getElementById('bhProbe').disabled")
 assert page.locator('#bhExport').is_disabled()
 print('PASS: unknown, 4112, estimate validation/save, OEM priority, separate history/chart, 5 themes / 3 widths, logout, no JS errors')
 b.close()
