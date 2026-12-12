from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
import mimetypes, re, os
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat();old=(datetime.now(timezone.utc)-timedelta(hours=2)).isoformat()
def f(id,display,number=None,group='climate',stamp=now,quality='ok'):return dict(id=id,group=group,label=id,display=display,number=number,quality=quality,capturedAt=stamp)
fields=[f('battery','47 %',47,'energy'),f('range','229 km',229,'energy'),f('charge_power','0 kW',0,'energy'),f('mileage','488 km',488,'maintenance'),f('inspection_days','562 天',562,'maintenance'),f('inspection_km','29500 km',29500,'maintenance'),f('climate','已關閉'),f('climate_remaining','0 分鐘',0),f('climate_target','23°C',23),f('climate_mode','一般空調'),f('climate_target_f','73.4°F',73.4),*[f(i,v,group='settings') for i,v in [('windowHeatingEnabled','停用'),('climatizationAtUnlock','啟用'),('zoneFrontLeftEnabled','啟用'),('zoneFrontRightEnabled','啟用'),('zoneRearLeftEnabled','停用'),('zoneRearRightEnabled','停用')]]]
fields.append(f('battery_care','啟用',group='settings',stamp=old))
response=dict(csrf='test',status=dict(mode='simulation',controlsEnabled=True,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=47,batteryAt=now,state='off',capturedAt=now,driveState='off',driveAt=now),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now,complete=True,fields=fields))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1536,'height':960},service_workers='block');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url);path=u.path
  if u.hostname!='local.test':r.abort();return
  f=root/path.lstrip('/') if path!='/' else root/'index.html'
  if f.is_file():r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.fulfill(status=404,body='')
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate('''r=>{window.mockResponse=r;window.calls=[];window.fetch=async(url,opts)=>{calls.push([opts?.method||'GET',url]);return {ok:true,json:async()=>url==='/api/status'?mockResponse:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});}''',response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js']:page.add_script_tag(content=(root/name).read_text())
 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("document.getElementById('vcMileage').textContent==='488 km' && document.getElementById('scServiceDays').textContent==='562 天'")
 assert page.locator('#v708MenuToggle').is_visible() and not page.locator('#v708Sidebar').is_visible()
 assert page.locator('#v708MenuToggle').get_attribute('aria-expanded')=='false'
 assert page.evaluate("getComputedStyle(document.body).paddingLeft")=='0px'
 page.locator('#v708MenuToggle').click();assert page.locator('#v708Sidebar').is_visible()
 assert page.evaluate("getComputedStyle(document.body).paddingLeft")=='205px'
 page.locator('#v708MenuToggle').click();assert not page.locator('#v708Sidebar').is_visible()
 page.locator('#v708MenuToggle').click();page.keyboard.press('Escape');assert not page.locator('#v708Sidebar').is_visible()
 for width in [1536,1280,1100,768,390,320]:
  page.set_viewport_size({'width':width,'height':960})
  page.locator('#v708MenuToggle').click();assert page.locator('#v708Sidebar').is_visible(),width
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,page.evaluate('document.documentElement.scrollWidth'))
  page.locator('[data-v70-tab=climatecenter]').click();assert page.locator('#climatecenter').is_visible() and not page.locator('#v708Sidebar').is_visible()
  assert page.locator('#v709Home').is_visible();page.locator('#v709Home').click();assert page.locator('#vehicle').is_visible() and not page.locator('#v708Sidebar').is_visible()
 page.set_viewport_size({'width':1536,'height':960})
 assert page.locator('#vcServiceCard').is_visible() and page.locator('#vcMileageCard').count()==0
 assert not page.locator('#vehicleMaintenance').is_visible()
 assert not page.locator('#climatecenter').is_visible()
 assert page.locator('#vcClimateCard').count()==0
 assert page.locator('#v710ClimateStatus').is_visible()
 assert page.locator('#v706CockpitState').inner_text()=='已關閉'
 stamp_pattern=r'^\d{4}/\d{1,2}/\d{1,2} \d{1,2}:\d{2}:\d{2}$'
 for ident in ['vcBatteryMeta','vcRangeMeta','vcChargeMeta','vcMileageMeta','scServiceDaysMeta','scServiceKmMeta','v706CockpitStateMeta','v706CockpitReportedMeta']:
  assert re.fullmatch(stamp_pattern,page.locator('#'+ident).inner_text()),(ident,page.locator('#'+ident).inner_text())
  assert page.locator('#'+ident).get_attribute('title'),ident
 page.evaluate("old=>{mockResponse.status.observation.capturedAt=old;mockResponse.status.observation.batteryAt=old;mockResponse.snapshot.fields.find(f=>f.id==='range').capturedAt=old;return update()}",old)
 assert page.locator('#vcBatteryCard').get_attribute('data-state')=='stale'
 assert page.locator('#vcRangeCard').get_attribute('data-state')=='stale'
 assert page.locator('#v710ClimateStatus').get_attribute('data-state')=='stale'
 assert re.fullmatch(stamp_pattern,page.locator('#v706CockpitStateMeta').inner_text())
 assert '較舊' in page.locator('#v706CockpitStateMeta').get_attribute('title')
 page.evaluate("now=>{mockResponse.status.observation.capturedAt=now;mockResponse.status.observation.batteryAt=now;mockResponse.snapshot.fields.find(f=>f.id==='range').capturedAt=now;return update()}",now)
 assert page.locator('#v706CockpitReported').inner_text()=='23°C'
 page.locator('.vehicle-functions summary').click();assert re.fullmatch(stamp_pattern,page.locator('#vehicleFunctions .setting-meta').inner_text());page.locator('.vehicle-functions summary').click()
 assert page.locator('#v706Climate').inner_text()=='開啟空調'
 page.locator('#v706Plus').click();assert page.locator('#v706TempValue').inner_text()=='24.5°C' and page.locator('#v70TempValue').text_content()=='24.5°C'
 page.locator('#v706Minus').click();assert page.locator('#v70TempValue').text_content()=='24.0°C'
 page.locator('#v706Climate').click();assert page.locator('#climateConfirmModal').is_visible();page.locator('#climateConfirmCancel').click()
 for width in [1536,1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':960})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.locator('#v706Climate').is_visible(),(width,theme)
   assert page.locator('#v710ClimateStatus').is_visible(),(width,theme)
   assert not page.locator('#climateMetric .metric-hero').is_visible(),(width,theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
 page.set_viewport_size({'width':1536,'height':1120});page.evaluate("window.scrollTo(0,0)")
 if os.getenv('COCKPIT_SCREEN'):page.screenshot(path=os.environ['COCKPIT_SCREEN'])
 if os.getenv('MENU_SCREEN'):
  page.locator('#v708MenuToggle').click();page.screenshot(path=os.environ['MENU_SCREEN']);page.locator('#v708MenuToggle').click()
 page.locator('#v706CockpitClimate .v706-climate-link').click();assert page.locator('#climatecenter').is_visible() and not page.locator('#vehicle').is_visible()
 assert page.locator('[data-v70-tab=climatecenter]').get_attribute('aria-current')=='page'
 assert page.locator('#v70ClimateState').inner_text()=='已關閉' and page.locator('#v70TempReported').inner_text()=='23°C'
 assert page.locator('#v70SeatFL').get_attribute('data-state')=='enabled' and page.locator('#v70SeatRR').get_attribute('data-state')=='disabled'
 assert page.locator('#v70SeatFLValue').inner_text()=='啟用' and page.locator('#v70SeatRLValue').inner_text()=='停用'
 assert page.locator('#v70WindowHeating').text_content()=='停用' and page.locator('#v70UnlockClimate').text_content()=='啟用'
 assert page.locator('#v70Climate').inner_text()=='開啟空調'
 page.locator('#v70Plus').click();assert page.locator('#v706TempValue').text_content()=='24.5°C'
 page.locator('#v70Minus').click();assert page.locator('#v706TempValue').text_content()=='24.0°C'
 assert not page.locator('#v70FeatureWindow').is_visible()
 page.locator('.v70-features summary').click();assert page.locator('#v70FeatureWindow').is_visible()
 page.locator('.v70-features summary').click();assert not page.locator('#v70FeatureWindow').is_visible()
 page.evaluate("document.getElementById('quick-climate').dataset.pending='true';document.getElementById('quick-climate').setAttribute('aria-busy','true');document.getElementById('quick-climate').disabled=true")
 page.wait_for_function("document.getElementById('v706Climate').dataset.pending==='true' && document.getElementById('v706Climate').disabled && document.getElementById('v70Climate').disabled")
 page.evaluate("document.getElementById('quick-climate').dataset.pending='false';document.getElementById('quick-climate').setAttribute('aria-busy','false');document.getElementById('quick-climate').disabled=false")
 page.wait_for_function("!document.getElementById('v70Climate').disabled")
 assert page.locator('.v705-car-art img').evaluate('img=>img.complete&&img.naturalWidth>0')
 assert not page.locator('#climatecenter').get_by_text('73.4°F').count()
 page.screenshot(path=os.getenv('CLIMATE_SCREEN','/tmp/v705-climate.png'))
 page.locator('#v70Climate').click();assert page.locator('#climateConfirmModal').is_visible();page.locator('#climateConfirmCancel').click()
 assert not page.evaluate("calls.some(([m])=>m==='POST')")
 page.evaluate('''old=>{mockResponse.snapshot.fields.find(f=>f.id==='zoneFrontLeftEnabled').capturedAt=old;mockResponse.snapshot.fields=mockResponse.snapshot.fields.filter(f=>f.id!=='zoneRearRightEnabled');mockResponse.status.observation.state='on';return update()}''',old)
 assert page.locator('#v70SeatFL').get_attribute('data-state')=='stale' and page.locator('#v70SeatRR').get_attribute('data-state')=='unknown'
 assert '較舊' in page.locator('#v70SeatFLValue').inner_text() and page.locator('#v70SeatRRValue').inner_text()=='待確認'
 assert page.locator('#v70Climate').inner_text()=='關閉空調' and page.locator('#v706Climate').text_content().strip()=='關閉空調'
 for width in [1536,1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':960})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.locator('#v70Climate').is_visible(),(width,theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme,page.evaluate('document.documentElement.scrollWidth'))
 page.locator('#v709Home').click()
 page.evaluate("()=>{mockResponse.snapshot.fields=mockResponse.snapshot.fields.filter(f=>f.group!=='settings');mockResponse.snapshot.savedAt=new Date().toISOString();return update()}")
 assert page.locator('#vehicle').is_visible() and page.locator('#v706Climate').is_visible()
 assert not page.locator('.vehicle-functions').is_visible()
 assert page.locator('#v70Parking').get_attribute('href') is None
 assert page.locator('#v70Stations').get_attribute('href') is None
 assert page.locator('#scFull + #v70Parking + #v70Stations').count()==1
 page.evaluate("""()=>{mockResponse.status.mode='live';mockResponse.snapshot.fields.push({id:'position_lat',group:'position',label:'緯度',display:'25.01',number:25.01,path:'/data/parkingposition/data/lat',quality:'ok',capturedAt:new Date().toISOString()});mockResponse.snapshot.fields.push({...mockResponse.snapshot.fields.at(-1),id:'position_lon',label:'經度',number:121.01,path:'/data/parkingposition/data/lon'});return update()}""")
 assert page.locator('#v70Parking').get_attribute('href')=='https://www.google.com/maps/search/?api=1&query=25.01%2C121.01'
 assert '121.01' in page.locator('#v70Stations').get_attribute('href')
 page.evaluate("()=>{mockResponse.auth.hasTokens=false;return update()}")
 assert page.locator('#v70Parking').get_attribute('href') is None
 assert page.locator('#v70Stations').get_attribute('aria-disabled')=='true'
 assert not errors,errors
 print('PASS unified climate status, timestamp-only metadata and stale safety state, settings scope')
 print('PASS direct cockpit shortcut without opening menu, collapsed default, header map icon order, valid coordinate links, disabled after logout')
 print('PASS dedicated climate tab, cockpit navigation, all four seat states, stale/missing, Celsius, modal cancel, all 5 themes and 5 viewport widths; no unexpected POSTs')
 b.close()
