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
 page.locator('#tab-vehicle').click();page.locator('#vcServiceCard').click();assert page.locator('#health').is_visible()
 page.locator('#tab-vehicle').click();page.locator('#vcLockCard').click();assert page.locator('#guard').is_visible()
 page.locator('#tab-vehicle').click()
 for width in [1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
   for id in ['vcLockCard','vcCampCard','vcServiceCard']:assert page.locator('#'+id).is_visible(),(width,theme,id)
   assert page.locator('#vcClimateCard').is_visible()==(theme in ['cockpit','rssport'])
 page.set_viewport_size({'width':1280,'height':1000});page.evaluate("document.documentElement.dataset.theme='rssport'")
 if os.getenv('AUDI_SCREENSHOT'):page.locator('.vc-overview').screenshot(path=os.environ['AUDI_SCREENSHOT'])
 assert not errors,errors
 assert not any(method=='POST' for method,path in page.evaluate('calls')),page.evaluate('calls')
 print('PASS V6.9 cockpit merged cards, stale climate, guard count, camping estimate parity, navigation, responsive themes, no unsolicited commands')
 b.close()
