from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
import mimetypes, os, re
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat()
def f(id,display,number=None):return dict(id=id,group='energy',label=id,display=display,number=number,quality='ok',capturedAt=now)
response=dict(csrf='test',status=dict(mode='simulation',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=50,batteryAt=now,state='off',capturedAt=now),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=[f('battery','50 %',50),f('range','221 km',221),f('charge_power','7 kW',7),f('charging','充電中'),f('plug','已連接'),f('charge_led','綠色'),f('charge_scenario','immediate')]))
old=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
response['snapshot']['fields'] += [dict(f('inspection_days','565 天',565),group='maintenance',label='距定期保養',capturedAt=old),dict(f('inspection_km','29600 km',29600),group='maintenance',label='距保養里程',capturedAt=old)]
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':1000},service_workers='block');errors=[];calls=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);path=u.path
  if u.hostname!='local.test':r.abort();return
  if path.startswith('/api/'):
   calls.append((r.request.method,path));r.fulfill(json=response if path=='/api/status' else []);return
  f=root/path.lstrip('/') if path!='/' else root/'index.html'
  if f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.fulfill(status=404,body='')
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate("""r=>{window.mockResponse=r;window.calls=[];window.fetch=async(url,opts)=>{calls.push([opts?.method||'GET',url]);return {ok:true,json:async()=>url==='/api/status'?mockResponse:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});location.hash='smart';}""",response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js']:page.add_script_tag(content=(root/name).read_text())
 page.set_default_timeout(3500)
 page.wait_for_function("document.querySelector('#v3Soc').textContent==='50%'")

 menu=page.locator('#recordsMenu');toggle=page.locator('#recordsToggle')
 primary=['vehicle','guard','batterycenter','camper'];secondary=['charges','health','parking','trips','history','diagnostics']
 assert page.locator('.dashboard-tabs > [role=tab]').evaluate_all('es=>es.map(e=>e.id.slice(4))')==primary
 assert menu.locator('[role=tab]').evaluate_all('es=>es.map(e=>e.id.slice(4))')==secondary
 assert not menu.is_visible()
 for key in primary+secondary:
  if key in secondary: toggle.click();assert menu.is_visible()
  page.locator('#tab-'+key).click();assert page.locator('#'+key).is_visible();assert not menu.is_visible()
  assert page.locator('[role=tab][aria-selected=true]').count()==1
  assert page.locator('#recordsLabel').inner_text()=='更多功能'
  assert page.locator('#recordsDropdown').get_attribute('data-active')==str(key in secondary).lower()
 page.locator('#tab-vehicle').click()
 page.locator('#vcQuickHealth').click();assert page.locator('#health').is_visible();assert not menu.is_visible()
 page.evaluate("location.hash='history'");page.wait_for_function("!document.querySelector('#history').hidden")
 toggle.focus();page.keyboard.press('ArrowDown');assert page.locator('#tab-history').evaluate('e=>e===document.activeElement')
 page.keyboard.press('ArrowUp');page.keyboard.press('Enter');assert page.locator('#trips').is_visible();assert not menu.is_visible()
 toggle.focus();page.keyboard.press('ArrowRight');assert page.locator('#vehicle').is_visible()
 page.keyboard.press('ArrowLeft');assert toggle.evaluate('e=>e===document.activeElement')
 page.keyboard.press('ArrowDown');assert menu.is_visible();page.keyboard.press('Escape');assert not menu.is_visible();assert toggle.evaluate('e=>e===document.activeElement')
 toggle.click();page.locator('body').dispatch_event('click');assert not menu.is_visible()
 for width in [1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.locator('.dashboard-tabs > [role=tab]:visible').count()==4
   toggle.click();box=menu.bounding_box();assert box['x']>=0 and box['x']+box['width']<=width,(width,theme,box)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
   page.locator('#tab-health').click();assert page.locator('#health').is_visible();assert not menu.is_visible()
   page.locator('#tab-vehicle').click()
 for width,key in [(1280,'AUDI_NAV'),(390,'AUDI_MOBILE')]:
  page.set_viewport_size({'width':width,'height':900});page.evaluate("document.documentElement.dataset.theme='rssport';window.scrollTo(0,0)")
  page.evaluate("()=>{const img=document.querySelector('#galleryPhoto');img.src='images/q6-02.jpg';img.hidden=false;document.querySelector('#galleryFallback').hidden=true}")
  toggle.click();page.wait_for_timeout(100)
  if os.getenv(key):page.screenshot(path=os.environ[key],animations='disabled')
  toggle.click()
 assert not errors,errors
 assert not any(method=='POST' for method,path in page.evaluate('calls')),page.evaluate('calls')
 print('PASS: 4 primary tabs, 6 secondary destinations, keyboard, outside dismissal, shortcut, hash, 20 layouts, no POST')
 b.close()
