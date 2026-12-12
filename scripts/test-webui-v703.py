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
 for name in ['site.css','cockpit.css','smart.css','webui-v70.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate("""r=>{window.mockResponse=r;window.calls=[];window.fetch=async(url,opts)=>{calls.push([opts?.method||'GET',url]);return {ok:true,json:async()=>url==='/api/status'?mockResponse:[]};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});location.hash='smart';}""",response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js','webui-v70.js']:page.add_script_tag(content=(root/name).read_text())
 page.wait_for_function("document.querySelector('#energy .energy-summary-main')!==null")

 page.evaluate("document.documentElement.dataset.theme='rssport'")
 page.wait_for_function("document.querySelector('#scServiceDays').textContent==='565 天'")
 assert page.locator('#vcServiceCard').is_visible() and page.locator('#scServiceDaysMeta').inner_text().startswith('較舊資料')
 assert page.locator('#smart .sc-grid').count()==0
 assert page.locator('#vcClimate').inner_text()=='已關閉'
 assert page.locator('#scCamp').inner_text()=='待機 / 未確認'
 assert page.locator('#scCampEstimate').inner_text()=='可用時間估算：'+page.locator('#v3CampTime').text_content()
 assert '未關閉回報 0 項' in page.locator('#scGuardDetail').inner_text()
 assert '待確認' in page.locator('#scGuardDetail').inner_text()
 # Actual normalized door field labels, including old and new reports.
 base=response['snapshot']['fields']
 fields=base+[dict(f('door_lock','已上鎖'),group='access',label='中央門鎖'),dict(f('doors','未關閉'),group='access',label='左前門')]
 page.evaluate('fs=>{mockResponse.snapshot.fields=fs;return update()}',fields)
 print('guard:',page.locator('#vcLock').inner_text(),page.locator('#scGuardDetail').inner_text())
 assert page.locator('#vcLock').inner_text()=='已上鎖'
 assert '未關閉回報 1 項' in page.locator('#scGuardDetail').inner_text()
 old_fields=[dict(row,capturedAt=old) if row['id']=='doors' else row for row in fields]
 page.evaluate('fs=>{mockResponse.snapshot.fields=fs;return update()}',old_fields)
 assert '未關閉回報 0 項' in page.locator('#scGuardDetail').inner_text() and '待確認' in page.locator('#scGuardDetail').inner_text()
 page.evaluate("()=>{mockResponse.status.observation.state='on';return update()}")
 assert page.locator('#vcClimate').inner_text()=='運作中' and page.locator('#quick-climate').inner_text()=='關閉空調'
 page.evaluate("()=>{mockResponse.status.observation.state='off';return update()}")
 assert page.locator('#quick-climate').inner_text()=='開啟空調'
 page.evaluate("()=>{mockResponse.status.observation.capturedAt='2000-01-01T00:00:00Z';return update()}")
 assert '較舊' in page.locator('#vcClimateMeta').inner_text()
 assert page.locator('#vcClimate').inner_text()=='已關閉'
 page.locator('#vcClimateCard').click();assert page.locator('#vehicleClimateSection').is_visible() and not page.locator('#camper').is_visible()
 page.locator('#vcCampCard').click();assert page.locator('#camper').is_visible()
 page.evaluate("document.getElementById('tab-vehicle').click()");page.locator('#vcServiceCard').click();assert page.locator('#health').is_visible()
 page.evaluate("document.getElementById('tab-vehicle').click()");page.locator('#vcLockCard').click();assert page.locator('#guard').is_visible()
 page.evaluate("document.getElementById('tab-vehicle').click()")
 for width in [1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
   for id in ['vcLockCard','vcCampCard','vcServiceCard']:assert page.locator('#'+id).is_visible(),(width,theme,id)
   assert page.locator('#vcClimateCard').is_visible()==(theme in ['cockpit','rssport'])
 page.set_viewport_size({'width':1280,'height':1000});page.evaluate("document.documentElement.dataset.theme='rssport'")
 if os.getenv('AUDI_SCREENSHOT'):page.locator('.vc-overview').screenshot(path=os.environ['AUDI_SCREENSHOT'])
 # V7 desktop actions mirror original controls and their pending state.
 assert page.locator('#v70Read').is_visible() and page.locator('#v70Wake').is_visible()
 page.evaluate("()=>{mockResponse.status.observation.driveState='off';mockResponse.status.observation.driveAt=new Date().toISOString();return update()}")
 page.wait_for_function("document.getElementById('v70Climate').dataset.action==='start'")
 page.mouse.move(0,0);page.wait_for_timeout(350)
 assert page.locator('#v70Climate').is_visible() and page.locator('#v70Climate').inner_text()=='開啟空調'
 assert page.locator('#v70Climate').evaluate('(b)=>getComputedStyle(b).backgroundColor')=='rgb(21, 128, 61)'
 page.locator('#v70Plus').click();assert page.locator('#v70TempValue').inner_text()=='24.5°C'
 page.locator('#v70Night').click();assert page.evaluate("document.documentElement.classList.contains('sc-night')")
 page.locator('#v70Night').click();assert not page.evaluate("document.documentElement.classList.contains('sc-night')")
 page.locator('[data-v70-tab=camper]').click();assert page.locator('#camper').is_visible() and page.locator('#v70Read').is_visible()
 page.locator('[data-v70-tab=vehicle]:not([data-v70-section])').click();assert page.locator('#vehicle').is_visible()
 assert page.locator('#v70Parking').get_attribute('href') is None
 page.screenshot(path='/tmp/v70-preview.png')
 assert not errors,errors
 assert not any(method=='POST' for method,path in page.evaluate('calls')),page.evaluate('calls')
 # Use a mock live account with paired position and capture actual delegated POSTs.
 page.evaluate("""()=>{mockResponse.status.mode='live';mockResponse.status.observation.driveState='unknown';mockResponse.status.observation.driveAt=null;mockResponse.snapshot.fields.push({id:'position_lat',group:'position',label:'緯度',display:'25.01',number:25.01,path:'/data/parkingposition/data/lat',quality:'ok',capturedAt:new Date().toISOString()});mockResponse.snapshot.fields.push({...mockResponse.snapshot.fields.at(-1),id:'position_lon',label:'經度',number:121.01,path:'/data/parkingposition/data/lon'});window.confirm=()=>true;window.mockPost=[];window.fetch=async(url,opts)=>{if(opts?.method==='POST'){let body=JSON.parse(opts.body);mockPost.push(url);return {ok:true,json:async()=>({id:body.requestId,state:'running'})};}if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>({id:url.split('/').pop(),state:'succeeded',createdAt:new Date(Date.now()-1000).toISOString()})};return {ok:true,json:async()=>url==='/api/status'?mockResponse:[]};};return update()}""")
 page.wait_for_function("document.getElementById('v70Parking').hasAttribute('href')")
 assert page.locator('#v70Parking').get_attribute('href')=='https://www.google.com/maps/search/?api=1&query=25.01%2C121.01'
 assert '121.01' in page.locator('#v70Stations').get_attribute('href')
 page.locator('#v70Wake').click();page.wait_for_function("mockPost.includes('/api/vehicle/refresh')")
 page.wait_for_function("!document.getElementById('v70Read').disabled")
 page.locator('#v70Read').click();page.wait_for_function("mockPost.includes('/api/vehicle/read')")
 assert page.locator('#readProgress').is_visible()
 page.wait_for_function("document.getElementById('readProgressState').textContent==='車況讀取完成'")
 page.locator('#readProgressDone').click()
 page.evaluate("()=>{mockResponse.status.observation.state='on';return update()}")
 page.wait_for_function("document.getElementById('v70Climate').dataset.action==='stop'")
 page.mouse.move(0,0);page.wait_for_timeout(350)
 assert page.locator('#v70Climate').inner_text()=='關閉空調' and page.locator('#v70Climate').evaluate('(b)=>getComputedStyle(b).backgroundColor')=='rgb(185, 28, 28)'
 page.locator('#v70Climate').click();page.wait_for_function("mockPost.includes('/api/vehicle/stop')")
 # V7.0.3: reported temperature, confirmation and nonblocking animation.
 page.wait_for_function("!manualClimatePending")
 page.evaluate("""()=>{mockResponse.status.observation.state='off';mockResponse.snapshot.fields.push({id:'climate_target',group:'climate',label:'設定溫度',display:'23 °C',number:23,quality:'ok',capturedAt:new Date().toISOString()});mockResponse.status.recoveryRequired=true;return update()}""")
 assert not page.locator('#modeNote').is_visible()
 assert page.locator('#v70TempReported').inner_text()=='23 °C'
 page.locator('#v70Climate').click();assert page.locator('#climateConfirmModal').is_visible()
 assert '前次空調指令尚未確認' in page.locator('#climateConfirmBody').inner_text()
 assert page.locator('#climateConfirmTempValue').inner_text()=='23 °C'
 page.locator('#climateConfirmCancel').click();page.wait_for_function("!climateDialogPending")
 assert not page.evaluate("mockPost.includes('/api/vehicle/start')")
 # Revalidate a change while the confirmation is open.
 page.locator('#v70Climate').click();page.evaluate("()=>{mockResponse.status.observation.driveState='on';mockResponse.status.observation.driveAt=new Date().toISOString();return update()}")
 page.locator('#climateConfirmSubmit').click();page.wait_for_function("!climateDialogPending")
 assert not page.evaluate("mockPost.includes('/api/vehicle/start')")
 page.evaluate("()=>{mockResponse.status.observation.driveState='off';mockResponse.status.recoveryRequired=false;return update()}")
 page.evaluate("""()=>{window.opDone=false;const baseFetch=window.fetch;window.fetch=async(url,opts)=>{if(url==='/api/vehicle/start'){mockPost.push(url);await new Promise(r=>setTimeout(r,400));return {ok:true,json:async()=>({id:JSON.parse(opts.body).requestId,state:'running'})};}if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>({id:url.split('/').pop(),state:opDone?'outcome_unknown':'running',error:'vehicle_confirmation_timeout'})};return baseFetch(url,opts);};}""")
 page.locator('#v70Climate').click();assert page.locator('#climateConfirmModal').is_visible()
 page.screenshot(path='/tmp/v703-modal.png')
 page.locator('#climateConfirmSubmit').click();page.wait_for_function("document.getElementById('v70Climate').dataset.pending==='true'")
 assert page.locator('#v70Climate').is_disabled()
 assert page.locator('#v70Climate').evaluate("b=>getComputedStyle(b,'::before').animationName")=='v703-spin'
 assert page.locator('#v70Climate').get_attribute('aria-busy')=='true'
 page.wait_for_function("!!operation")
 assert page.locator('#v70Climate').is_disabled()
 page.evaluate("()=>{opDone=true;return update()}");page.wait_for_function("!manualClimatePending&&!document.getElementById('v70Climate').disabled")
 assert '指令結果尚未確認' in page.locator('#message').text_content()
 assert page.evaluate("mockPost.filter(x=>x==='/api/vehicle/start').length") == 1
 page.screenshot(path='/tmp/v703-preview.png')
 print('PASS V7.0.3 live note, reported temperature, modal cancel and revalidation, spinner and timeout')
 page.evaluate("()=>{mockResponse.auth.hasTokens=false;return update()}")
 assert page.locator('#v70Parking').get_attribute('href') is None
 assert page.locator('#v70Wake').is_disabled()
 assert page.locator('#v70Read').is_disabled()
 assert not errors,errors
 print('PASS V7.0 sidebar, quick actions, local temperature, night mode, cockpit cards, navigation, responsive themes, no unsolicited commands')
 b.close()
