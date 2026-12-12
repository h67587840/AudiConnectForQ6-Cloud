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
 page.wait_for_function("document.querySelector('#energy .energy-summary-main')!==null")
 assert page.locator('#tab-smart').count()==0
 assert page.locator('#tab-vehicle').inner_text()=='智慧中心'
 assert page.locator('#vehicleTitle').inner_text()=='智慧中心'
 assert page.locator('#vehicle #smart').is_visible()
 assert page.locator('#quick-read').is_visible()
 assert page.locator('#quick-climate').is_visible()
 assert page.locator('#quick-refresh').is_visible()
 page.wait_for_function("document.querySelector('#scServiceDays').textContent==='565 天'")
 assert page.locator('#scServiceKm').inner_text()=='29600 km'
 assert '較舊資料' in page.locator('#scServiceDaysMeta').inner_text()
 assert '較舊資料' in page.locator('#scServiceKmMeta').inner_text()
 assert page.locator('#scSoc,#scProgress,#scRange').count()==0
 assert page.locator('.vc-status-grid > button').count()==6
 assert page.locator('#smart .sc-grid article').count()==0
 assert page.get_by_role('heading',name='智慧情境與擴充').count()==0
 assert not page.locator('.remote-permissions').is_visible()
 assert page.locator('#accountMenu #scInstallApp').count()==1
 assert page.locator('#smart .sc-grid button[data-vc-tab]').count()==0
 assert page.locator('.vehicle-control-grid,.vc-control-head').count()==0
 assert page.locator('#quickActions button').count()==8
 assert page.locator('#vehicle #read,#vehicle #start,#vehicle #stop,#vehicle #refresh,#vehicle #scNight,#vehicle #vcQuickCamp,#vehicle #vcQuickGuard,#vehicle #vcQuickHealth').count()==0
 for id in ['vcBatteryLink','basicBatteryLink','vcQuickCamp','vcQuickGuard','vcQuickHealth','scNight']:
  assert page.locator('#'+id+' svg').count()==1
 assert page.locator('#battery').inner_text()=='50%'
 assert page.locator('#vcBattery').text_content()=='50%'
 assert page.locator('#vehicle [role=tabpanel]').count()==0
 assert page.locator('[role=tab]').count()==10
 for wdt in [1280,768,390,320]:
  page.set_viewport_size({'width':wdt,'height':1000})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(wdt,theme)
   assert page.locator('#smart').is_visible()
 page.set_viewport_size({'width':1280,'height':1000});page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.evaluate('document.activeElement?.blur()')
 page.evaluate('window.scrollTo(0,0)')
 if os.getenv('AUDI_SCREENSHOT'):page.screenshot(path=os.environ['AUDI_SCREENSHOT'],animations='disabled',full_page=True)
 # Homepage shortcut really arms the existing local monitor, once only.
 assert page.locator('#vcGuardArmLabel').inner_text()=='哨兵監視啟動'
 page.locator('#vcGuardArm').click();assert page.locator('#guard').is_visible();assert page.locator('#v3Disarm').is_enabled()
 assert page.locator('#v3GuardLog li').filter(has_text='啟動快照監控').count()==1
 page.locator('#tab-vehicle').click();assert page.locator('#vcGuardArmLabel').inner_text()=='哨兵監視中'
 page.locator('#vcGuardArm').click();assert page.locator('#v3GuardLog li').filter(has_text='啟動快照監控').count()==1
 page.locator('#v3Disarm').click();page.locator('#tab-vehicle').click();assert page.locator('#vcGuardArmLabel').inner_text()=='哨兵監視啟動'
 page.locator('#scNight').click();assert page.locator('html').evaluate("e=>e.classList.contains('sc-night')")
 page.locator('#scNight').click();assert not page.locator('html').evaluate("e=>e.classList.contains('sc-night')")
 for target,button in [('batterycenter','vcBatteryLink'),('camper','vcQuickCamp'),('guard','vcQuickGuard'),('health','vcQuickHealth')]:
  page.locator('#'+button).click();assert page.locator('#'+target).is_visible() and not page.locator('#smart').is_visible()
  page.locator('#tab-vehicle').click();assert page.locator('#smart').is_visible()
 page.locator('#tab-guard').click();page.evaluate("location.hash='remote'");page.wait_for_function("!document.querySelector('#vehicle').hidden")
 page.locator('#tab-guard').click();page.evaluate("location.hash='smart'");page.wait_for_function("!document.querySelector('#vehicle').hidden")
 # Night toggle must retain its icon and stay in sync with the camper page.
 page.locator('#scNight').click();assert page.locator('#scNight').get_attribute('aria-pressed')=='true'
 assert page.locator('#scNight svg').count()==1
 page.locator('#vcQuickCamp').click();assert page.locator('#camp3Night').get_attribute('aria-pressed')=='true'
 page.locator('#camp3Night').click();assert page.locator('#scNight').get_attribute('aria-pressed')=='false'
 page.locator('#tab-vehicle').click()
 for width,height in [(390,844),(320,568),(844,390)]:
  page.set_viewport_size({'width':width,'height':height})
  if width<=720:
   assert not page.locator('#quick-read').is_visible()
   page.locator('#quickToggle').click()
  page.locator('#vcQuickGuard').click()
  assert page.locator('#guard').is_visible()
  if width<=720:assert not page.locator('#quick-read').is_visible()
  page.locator('#tab-vehicle').click()
 page.set_viewport_size({'width':1280,'height':1000})
 page.evaluate("document.documentElement.dataset.theme='white'");page.locator('#basicBatteryLink').click();assert page.locator('#batterycenter').is_visible()
 page.locator('#tab-vehicle').click();page.evaluate("document.documentElement.dataset.theme='rssport'")
 def update_fields(fields):
  page.evaluate('fs=>{mockResponse.snapshot.fields=fs;return update()}',fields)
 base=[f for f in response['snapshot']['fields'] if not f['id'].startswith('inspection_')]
 days=dict(f('inspection_days','0 天',0),group='maintenance');km=dict(f('inspection_km','-12 km',-12),group='maintenance')
 update_fields(base+[days,km]);assert page.locator('#scServiceDays').inner_text()=='0 天';assert page.locator('#scServiceKm').inner_text()=='-12 km'
 assert '車端回報' in page.locator('#scServiceDaysMeta').inner_text()
 update_fields(base+[days,dict(days,number=1),dict(km,quality='invalid')]);assert page.locator('#scServiceDays').inner_text()=='—';assert page.locator('#scServiceKm').inner_text()=='—'
 update_fields(base+[dict(days,capturedAt='2099-01-01T00:00:00Z'),dict(km,capturedAt=None)]);assert '時間異常' in page.locator('#scServiceDaysMeta').inner_text();assert page.locator('#scServiceKm').inner_text()=='-12 km';assert '時間未知' in page.locator('#scServiceKmMeta').inner_text()
 update_fields(base);assert page.locator('#scServiceDays').inner_text()=='—';assert page.locator('#scServiceKm').inner_text()=='—'
 assert not any(method=='POST' for method,path in page.evaluate('calls')),page.evaluate('calls')
 # Loss of authorization disables homepage start; only existing identity lookup is permitted during mode change.
 page.evaluate("()=>{mockResponse.status.mode='live';mockResponse.auth.hasTokens=false;mockResponse.auth.blocked=true;return update()}")
 assert page.locator('#vcGuardArm').is_disabled()
 assert not errors,errors
 assert not any(method=='POST' and path!='/api/vehicle/identity' for method,path in page.evaluate('calls')),page.evaluate('calls')
 print('PASS: V4.3 hidden permissions, removed extension card, guarded homepage activation and single rail, 8 controls, 5 icon actions, no duplicate energy, fresh/stale/zero/negative/missing/conflict/future maintenance, synced night mode, legacy hashes, 20 responsive checks, no unsolicited POST, no JS errors')
 b.close()
