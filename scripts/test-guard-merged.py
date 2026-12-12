from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone, timedelta
import json,mimetypes,os,re
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
now=datetime.now(timezone.utc)-timedelta(seconds=10)
def field(id,label,display,t=now,quality='ok',group='access'):
 return dict(id=id,label=label,display=display,capturedAt=t.isoformat(),quality=quality,group=group)
fields=[field('door_lock','中央門鎖','已上鎖'),field('doors','引擎蓋 門蓋狀態','已關閉'),field('doors','尾門 門蓋狀態','已關閉'),field('windows','天窗 車窗狀態','已關閉'),field('lights','左側 停車燈狀態','運作中'),field('lights','右側 停車燈狀態','已關閉')]
for side in ['左前','右前','左後','右後']:
 fields.extend([field('doors',side+' 門蓋狀態','已關閉'),field('windows',side+' 車窗狀態','已關閉')])
response=dict(csrf='test',status=dict(mode='live',controlsEnabled=False,vehicleConfigured=True,busy=False,recoveryRequired=False,observation=dict(battery=50,batteryAt=now.isoformat(),state='off',capturedAt=now.isoformat()),camper=dict(phase='idle',active=False,cycles=0)),auth=dict(hasTokens=True,blocked=False),snapshot=dict(savedAt=now.isoformat(),complete=False,errors=['mock'],fields=fields))
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':1000},service_workers='block');errors=[];calls=[];loaded=set();page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  from urllib.parse import urlparse
  url=urlparse(r.request.url);path=url.path
  if path.startswith('/api/'):
   calls.append(path)
   r.fulfill(json=response if path=='/api/status' else []);return
  f=root/path.lstrip('/') if path!='/' else root/'index.html'
  if url.hostname=='local.test' and f.is_file():
   if f.name in ('q6-top.png','q6-front.png'):loaded.add(f.name)
   r.fulfill(path=str(f),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
  else:r.abort()
 page.route('**/*',route)
 page.set_content('<base href="https://local.test/">'+re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(root/'index.html').read_text()))
 for name in ['site.css','cockpit.css','smart.css']:page.add_style_tag(content=(root/name).read_text())
 page.evaluate("""r=>{window.mockResponse=r;window.calls=[];window.fetch=async(url)=>{calls.push(url);return {ok:true,json:async()=>mockResponse};};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}});location.hash='details';} """,response)
 for name in ['theme.js','cockpit.js','app.js','tabs.js','smart.js','modules.js']:page.add_script_tag(content=(root/name).read_text())
 page.wait_for_function("document.querySelector('#auth').textContent==='歡迎回來'")
 assert page.locator('#tab-details,#details,#v3GuardParts').count()==0
 assert page.locator('#tab-guard').get_attribute('aria-selected')=='true'
 assert page.locator('#guard').is_visible()
 assert page.locator('[role=tab]').count()==10
 assert page.locator('.access-overview').count()==1
 assert page.locator('#guard .q6-photo-top [data-part]').count()==11
 assert page.locator('#guard .q6-light-illustration').count()==1
 assert page.locator('#guard .q6-lamp[data-side=left]').get_attribute('data-state')=='warn'
 assert page.locator('#guard .q6-lamp[data-side=right]').get_attribute('data-state')=='ok'
 assert page.locator('#guard #fields details[data-group=access]').count()==1
 page.locator('#guard #fields details[data-group=access] summary').click();page.locator('#snapshotMeta summary').click();assert '1 個' in page.locator('#partial').inner_text()
 page.locator('#tab-vehicle').click();page.evaluate("document.documentElement.dataset.theme='rssport'");page.locator('#vcLockCard').click();assert page.locator('#guard').is_visible()
 page.locator('#v3Arm').click();assert page.locator('#v3Disarm').is_enabled()
 def apply(display,offset,quality='ok'):
  row=next(f for f in fields if f['id']=='doors' and f['label'].startswith('左前'));row.update(display=display,capturedAt=(now+timedelta(seconds=offset)).isoformat(),quality=quality)
  page.evaluate('r=>{mockResponse=r;return update()}',response)
 apply('未關閉',1);assert page.locator('#guard [data-part=frontLeftDoor]').get_attribute('class')=='access-part state-open';assert '左前' in page.locator('#v3GuardLog').inner_text();count=page.locator('#v3GuardLog li').count()
 apply('未關閉',1);assert page.locator('#v3GuardLog li').count()==count
 apply('已關閉',2,'missing');assert page.locator('#v3GuardLog li').count()==count
 apply('已關閉',3);assert '異常解除' in page.locator('#v3GuardLog').inner_text();assert page.locator('#v3GuardLog li').count()==count+1
 assert page.locator('#guard #fields details[data-group=access]').get_attribute('open') is not None
 page.locator('#guard #fields details[data-group=access] summary').click();page.locator('#snapshotMeta summary').click()
 page.locator('#v3Disarm').click();assert page.locator('#v3Arm').is_enabled();assert page.locator('#guard .q6-photo-top').is_visible();assert '手動停止' in page.locator('#v3GuardLog').inner_text()
 assert loaded=={'q6-top.png','q6-front.png'},loaded
 for width in [1280,768,390,320]:
  page.set_viewport_size({'width':width,'height':1000})
  for theme in ['white','dark','racing','cockpit','rssport']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
   assert page.locator('#guard .q6-photo-top').is_visible()
 page.set_viewport_size({'width':1280,'height':1000});page.evaluate("document.documentElement.dataset.theme='rssport'")
 if os.getenv('AUDI_SCREENSHOT'):page.locator('#guard').screenshot(path=os.environ['AUDI_SCREENSHOT'])
 assert set(page.evaluate('calls'))=={'/api/status'},page.evaluate('calls')
 assert not errors,errors
 print('PASS: single tab, legacy hash, cockpit navigation, 11 overlays, both lights, raw details, arm/disarm, event/recovery/dedup, 20 responsive checks, only existing local status API, no JS errors')
 b.close()
