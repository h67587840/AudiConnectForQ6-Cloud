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
 # V7.0.2: hide routine notes, preserve action warning and auto-camping protection.
 assert not page.locator('#smart').is_visible()
 assert page.locator('#scStatus').text_content()==''
 page.evaluate("()=>{mockResponse.status.recoveryRequired=true;mockResponse.status.observation.driveState='off';mockResponse.status.observation.driveAt=new Date().toISOString();return update()}")
 assert page.locator('#opInfo').text_content()==''
 assert not page.locator('#opInfo').is_visible()
 assert page.locator('#camperStart').is_disabled()
 assert not page.locator('#quick-climate').is_disabled()
 assert '前次空調指令尚未確認' in page.locator('#quick-climate').get_attribute('title')
 page.evaluate("window.confirm=()=>false")
 page.evaluate("document.getElementById('quick-climate').click()")
 assert not any(method=='POST' for method,path in page.evaluate('calls'))
 page.evaluate("()=>{mockResponse.status.busy=true;return update()}")
 assert page.locator('#opInfo').text_content()=='服務正在處理操作。'
 page.evaluate("()=>{mockResponse.status.busy=false;mockResponse.status.recoveryRequired=false;return update()}")
 assert page.locator('#opInfo').text_content()==''
 assert page.locator('#scFull').evaluate("b=>b.previousElementSibling.id==='v70Wake'")
 assert page.locator('#scFull').is_visible()
 assert not errors,errors
 print('PASS V7.0.2: routine notes hidden; busy notice, recovery confirmation, camper protection and fullscreen placement preserved')
 b.close()
