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
 page.evaluate("""r=>{window.mockResponse=r;window.calls=[];window.fetch=async(url,opts)=>{calls.push([opts?.method||'GET',url]);return {ok:true,json:async()=>url==='/api/status'?mockResponse:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});location.hash='batterycenter';}""",response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 scene=page.locator('#energyChargeScene');flow=scene.locator('.v45-energy-flow')
 def state(s):
  page.evaluate('r=>window.mockResponse=r',response)
  page.wait_for_function("s=>document.querySelector('#energyChargeScene').dataset.state===s",arg=s,timeout=9000)
 def field(id):return next(x for x in response['snapshot']['fields'] if x['id']==id)
 state('active');assert scene.is_visible();assert flow.evaluate("e=>getComputedStyle(e).animationName")=='v45EnergyFlow';assert page.locator('#v3Soc').inner_text()=='50%';assert page.locator('#v45Remaining').inner_text()=='240 分鐘';assert page.locator('#v45Plug').inner_text()=='已連接'
 assert page.locator('[data-soc-cell]').count()==20
 assert page.locator('#energy .energy-summary-board > article').count()==1
 assert page.locator('#energy .energy-summary-main #v3SocGauge').count()==1
 assert page.locator('#v3Soc').count()==1
 assert page.locator('#v3SocStamp').count()==1
 assert page.locator('[data-soc-cell]').evaluate_all("es=>es.map(e=>+e.getAttribute('width'))")==[13]*10+[0]*10
 assert page.evaluate("""async()=>{let im=new Image();im.src=document.querySelector('#energyChargeScene image').getAttribute('href');await im.decode();return im.naturalWidth===2048}""")
 if os.getenv('AUDI_SCREENSHOT'):page.locator('#energy .energy-summary-board').screenshot(path=os.environ['AUDI_SCREENSHOT'])
 for width in [1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
   assert scene.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
 page.set_viewport_size({'width':390,'height':1000})
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 if os.getenv('AUDI_MOBILE'):page.locator('#energy .energy-summary-board').screenshot(path=os.environ['AUDI_MOBILE'])
 page.emulate_media(reduced_motion='reduce');assert flow.evaluate("e=>getComputedStyle(e).animationName")=='none';page.emulate_media(reduced_motion='no-preference')
 field('charging')['display']='等待充電';state('connected');assert flow.evaluate("e=>getComputedStyle(e).animationName")=='none'
 field('plug')['display']='未連接';state('disconnected');assert scene.locator('.v45-cable-parked').is_visible()
 field('charging')['display']='充電中';state('conflict');assert flow.evaluate("e=>getComputedStyle(e).animationName")=='none'
 field('plug')['display']='已連接';state('active')
 field('charging')['capturedAt']='2000-01-01T00:00:00Z';state('connected');assert flow.evaluate("e=>getComputedStyle(e).animationName")=='none'
 field('plug')['capturedAt']='2000-01-01T00:00:00Z';state('unknown')
 field('charging')['capturedAt']=now;field('plug')['capturedAt']=now;state('active')
 response['status']['mode']='live';response['status']['vehicleConfigured']=False;response['auth']['hasTokens']=False;state('unknown');assert page.locator('#v3Charge').inner_text()=='—'
 assert not errors,errors
 assert not any(method=='POST' for method,path in page.evaluate('calls')),page.evaluate('calls')
 print('PASS: charging, connected, disconnected, conflict, stale, authorization, reduced motion, image loading, 20 layout checks, SOC gauge, no vehicle POSTs')
 b.close()
