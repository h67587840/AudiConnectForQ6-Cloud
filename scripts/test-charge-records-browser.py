from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
import mimetypes, os, re, base64
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
def f(id,display,number=None):return dict(id=id,group='energy',label=id,display=display,number=number,quality='ok',capturedAt=now)
response=dict(csrf='test',status=dict(mode='simulation',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=50,batteryAt=now,state='off',capturedAt=now),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[f('battery','50 %',50),f('range','221 km',221),f('charge_power','7 kW',7),f('charging','充電中'),f('plug','已連接'),f('charge_remaining','240 分鐘',240),f('target_soc','80 %',80),f('charge_led','綠色')]))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':1000},service_workers='block');errors=[];calls=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);path=u.path
  if u.hostname!='local.test':r.abort();return
  if path.startswith('/api/'):
   calls.append((r.request.method,path));r.fulfill(json=response if path=='/api/status' else []);return
  file=root/path.lstrip('/') if path!='/' else root/'index.html'
  if file.is_file():r.fulfill(path=str(file),content_type=mimetypes.guess_type(file)[0] or 'application/octet-stream')
  else:r.fulfill(status=404,body='')
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate("""r=>{window.mockResponse=r;window.calls=[];window.fetch=async(url,opts)=>{calls.push([opts?.method||'GET',url]);return {ok:true,json:async()=>url==='/api/status'?mockResponse:url.startsWith('/api/charges?')?window.mockCharges:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});location.hash='batterycenter';}""",response)
 t=datetime.now(timezone.utc)-timedelta(hours=3)
 samples=[dict(at=(t+timedelta(minutes=m)).isoformat(),state=state,soc=soc,type='AC',conflict=False) for m,state,soc in [(0,'charging',40),(15,'charging',55),(30,'charging',70),(35,'inactive',70),(80,'charging',70),(95,'charging',80)]]
 page.evaluate('r=>window.mockCharges={records:r,truncated:false}',samples)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("document.getElementById('scLogCount').textContent==='2'")
 assert page.locator('#scCapacity').input_value()=='94.9'
 assert '31.63' in page.locator('#scCost').inner_text()
 assert page.locator('#scTimeline tr').count()==2
 assert page.locator('#scLogComplete').inner_text()=='1'
 assert '31.63' in page.locator('#scTimeline tr').nth(1).inner_text()
 assert '95' in page.locator('#scTimeline tr').nth(1).inner_text()
 assert page.locator('#scChart').count()==0
 assert page.locator('#scTimeline tr').nth(0).inner_text().endswith('尚未觀測停止')
 page.locator('#scLogRate').select_option('scDc');assert '380' in page.locator('#scTimeline tr').nth(1).inner_text()
 page.locator('#scCapacity').fill('90');assert '30.00' in page.locator('#scCost').inner_text()
 page.locator('#scCapacity').fill('94.9');page.locator('#scLogRate').select_option('scHome')
 if os.getenv('AUDI_SCREENSHOT'):page.locator('#energyHistory').screenshot(path=os.environ['AUDI_SCREENSHOT'])
 if os.getenv('AUDI_COST'):page.locator('#energyCost').screenshot(path=os.environ['AUDI_COST'])
 for width in [1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
 page.locator('#scHistory').click();page.wait_for_function("document.getElementById('scLogCount').textContent==='2'");assert page.locator('#scTimeline tr').count()==2
 assert not errors,errors
 assert not any('/api/smart/history' in path or method=='POST' for method,path in page.evaluate('calls')),page.evaluate('calls')
 print('PASS: default capacity, cost, session table, rate change, manual capacity, 20 layout checks, repeated load, no old history or vehicle POST')
 b.close()
