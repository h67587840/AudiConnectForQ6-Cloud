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
 page.evaluate("""r=>{window.mockResponse=r;window.calls=[];window.posts=[];window.accept=false;window.confirm=message=>{window.lastConfirm=message;return accept;};window.fetch=async(url,opts)=>{calls.push([opts?.method||'GET',url]);if(opts?.method==='POST'){const body=JSON.parse(opts.body);posts.push({url,body});return {ok:true,json:async()=>({id:body.requestId,state:'running'})};}if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>({state:'succeeded'})};return {ok:true,json:async()=>url==='/api/status'?mockResponse:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});location.hash='smart';}""",response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js']:page.add_script_tag(content=(root/name).read_text())
 page.set_default_timeout(3500)
 page.wait_for_function("document.querySelector('#v3Soc').textContent==='50%'")


 assert page.locator('#quickActions button').count()==10
 assert page.locator('#quickActions button').evaluate_all('es=>new Set(es.map(e=>e.id)).size')==10
 assert page.locator('#vcQuickGuardLabel').inner_text()=='哨兵監控啟動'
 page.locator('#vcQuickGuard').click();assert page.locator('#guard').is_visible();assert page.locator('#v3Disarm').is_enabled()
 page.locator('#vcQuickGuard').click();assert page.locator('#v3GuardLog li').filter(has_text='啟動快照監控').count()==1
 assert page.locator('#vcQuickGuardLabel').inner_text()=='哨兵監控中'
 page.locator('#v3Disarm').click();assert page.locator('#vcQuickGuardLabel').inner_text()=='哨兵監控啟動'
 page.locator('#vcQuickCost').click();assert page.locator('#batterycenter').is_visible();assert page.locator('#energyCost').evaluate('e=>e===document.activeElement')
 for shortcut in ['vcQuickParking','vcQuickStations']:
  page.locator('#'+shortcut).click();assert page.locator('#parking').is_visible();assert '離線模擬' in page.locator('#parkingStatus').inner_text()
 # Valid live fixture, no Google network request (routing blocks external sites).
 page.evaluate("""()=>{mockResponse.status.mode='live';const t=new Date(Date.now()-1000).toISOString();mockResponse.snapshot.fields.push({id:'position_lat',group:'position',label:'lat',number:24.1,display:'24.1',quality:'ok',capturedAt:t,path:'position/lat'},{id:'position_lon',group:'position',label:'lon',number:120.6,display:'120.6',quality:'ok',capturedAt:t,path:'position/lon'});return update()}""")
 for shortcut,card in [('vcQuickParking','parkingLocationCard'),('vcQuickStations','parkingStationsCard')]:
  page.locator('#'+shortcut).click();assert page.locator('#'+card).is_visible();assert page.locator('#'+card).evaluate('e=>e===document.activeElement')
 assert page.evaluate('posts.length')==0
 page.locator('#vcQuickCamp').click();assert page.locator('#camper').is_visible();assert page.evaluate('posts.length')==0;assert '總時長' in page.evaluate('lastConfirm')
 page.locator('#camp52GoSettings').click();page.locator('#hours').fill('3');page.locator('#threshold').fill('35');page.evaluate('accept=true');page.locator('#vcQuickCamp').click();page.wait_for_function('posts.length===1');assert page.evaluate('posts[0].url')=='/api/camper/start';assert page.evaluate('posts[0].body.totalMinutes')==180;assert page.evaluate('posts[0].body.minBatteryPercent')==35;assert page.evaluate('posts[0].body.capacityKwh')==94.9;assert page.evaluate('posts[0].body.powerKw')==1.2
 page.evaluate("()=>{mockResponse.status.camper={active:true,phase:'running',cycles:1,totalMinutes:180,minBatteryPercent:35,sessionId:'abc',remainingSeconds:10000};return update()}")
 page.wait_for_function("document.querySelector('#vcQuickCampLabel').textContent==='露營模式運作中'");page.locator('#vcQuickCamp').click();assert page.evaluate('posts.length')==1
 page.evaluate("()=>{mockResponse.status.camper={active:false,phase:'idle',cycles:0};mockResponse.status.controlsEnabled=false;return update()}")
 assert page.locator('#vcQuickCamp').is_disabled()
 page.evaluate("()=>{mockResponse.auth.hasTokens=false;return update()}")
 assert page.locator('#vcQuickGuard').is_disabled()
 page.evaluate("()=>{mockResponse.status.mode='simulation';mockResponse.status.controlsEnabled=true;mockResponse.auth.hasTokens=true;return update()}")
 page.locator('#tab-vehicle').click()
 for width,height in [(1280,900),(768,768),(390,844),(320,568),(844,390)]:
  page.set_viewport_size({'width':width,'height':height})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   if width<=720:page.locator('#quickToggle').click()
   rail=page.locator('#quickRail').bounding_box();assert rail['y']>=0 and rail['y']+rail['height']<=height+1,(width,height,theme,rail)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,height,theme)
   page.locator('#vcQuickStations').click();assert page.locator('#parking').is_visible()
   if width<=720:assert not page.locator('#quickActions').is_visible()
   page.locator('#tab-vehicle').click()
 assert page.evaluate("posts.filter(p=>p.url!=='/api/vehicle/identity').length")==1,page.evaluate("posts")
 assert not errors,errors
 page.set_viewport_size({'width':1280,'height':900});page.evaluate("document.documentElement.dataset.theme='rssport';window.scrollTo(0,0)");page.evaluate("()=>{const img=document.querySelector('#galleryPhoto');img.src='images/q6-02.jpg';img.hidden=false;document.querySelector('#galleryFallback').hidden=true}")
 if os.getenv('AUDI_SCREENSHOT'):page.screenshot(path=os.environ['AUDI_SCREENSHOT'],animations='disabled')
 print('PASS: 11 shortcuts, guard idempotence, confirmation cancel/start, active camper no restart, authorization, parking and station focus, cost focus, 25 responsive layouts, only one mock control POST (excluding existing identity lookup)')
 b.close()
