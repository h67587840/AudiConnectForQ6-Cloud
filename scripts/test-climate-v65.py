from pathlib import Path
from playwright.sync_api import sync_playwright
import re
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html=re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(p/'index.html').read_text())
with sync_playwright() as w:
    b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    page=b.new_page(viewport={'width':1280,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html);page.add_style_tag(content=(p/'site.css').read_text())
    page.evaluate('''()=>{window.posts=[];window.confirms=[];window.rejectStart=false;window.confirm=(s)=>{confirms.push(s);return true};window.mock={mode:'live',driveMappingConfigured:false,controlsEnabled:true,vehicleConfigured:true,busy:false,recoveryRequired:false,observation:{state:'off',capturedAt:new Date().toISOString(),driveState:'unknown',driveAt:null},camper:{phase:'idle',active:false,cycles:0}};window.auth={hasTokens:true,blocked:false};window.result={state:'succeeded'};window.fetch=async(url,opts)=>{if(opts?.method==='POST'){const body=JSON.parse(opts.body);posts.push({url,body});result={state:'succeeded'};if(url.endsWith('/start')){if(rejectStart)result={state:'failed',error:'request_rejected|HTTP 403|Audi 4112'};else mock.observation.state='on';}if(url.endsWith('/stop')||url.endsWith('/refresh'))mock.observation.state='off';return {ok:true,json:async()=>({id:body.requestId,state:'running'})};}if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>result};return {ok:true,json:async()=>({csrf:'test',status:mock,auth,snapshot:null})};}}''')
    page.add_script_tag(content=(p/'app.js').read_text());btn=page.locator('#quick-climate');wake=page.locator('#quick-refresh');camp=page.locator('#camperStart')
    def action(a):page.wait_for_function('(a)=>document.querySelector("#quick-climate").dataset.action===a',arg=a)
    def change(js):page.evaluate(js+';update()');page.wait_for_timeout(50)
    action('start');assert btn.is_enabled() and wake.is_enabled() and camp.is_disabled()
    def color():return btn.evaluate('(b)=>getComputedStyle(b).backgroundColor')
    assert color()=='rgb(21, 128, 61)',color()
    # No battery/range/door fields and no mapping: explicit manual START still dispatches directly.
    btn.click();action('stop');assert btn.inner_text()=='關閉空調';assert color() in ('rgb(185, 28, 28)','rgb(153, 27, 27)'),color();assert page.evaluate('confirms.length')==0;assert page.evaluate('posts[0].body.confirmedParked===undefined')
    btn.click();action('start');assert page.evaluate('posts.map(x=>x.url)')==['/api/vehicle/start','/api/vehicle/stop'];assert page.evaluate('confirms.length')==0
    # While a manual command is running, even a changed observation cannot enable a duplicate action.
    change("mock.busy=true;mock.camper.phase='wait_start';mock.observation.state='on'")
    assert btn.is_disabled() and btn.get_attribute('data-pending')=='true' and btn.inner_text()=='關閉空調'
    assert color() not in ('rgb(21, 128, 61)','rgb(185, 28, 28)')
    change("mock.camper.phase='wait_final_stop';mock.observation.state='off'")
    assert btn.is_disabled() and btn.inner_text()=='開啟空調'
    change("mock.busy=false;mock.camper.phase='idle'");action('start');assert btn.is_enabled()
    # Fresh Drive Ready blocks START but not wakeup, even without valid climate timestamps.
    change("mock.observation.driveState='on';mock.observation.driveAt=new Date().toISOString()")
    action('blocked');assert btn.is_disabled() and wake.is_enabled() and camp.is_disabled();wake.click();page.wait_for_function("posts.length===3");assert page.evaluate('posts[2].url')=='/api/vehicle/refresh';page.wait_for_timeout(100)
    # A known ON climate can still be stopped while drive is on.
    change("mock.observation.state='on'");action('stop');assert btn.is_enabled();btn.click();action('blocked')
    # Expired and configured-but-unknown drive states do not gate manual START.
    change("mock.driveMappingConfigured=true;mock.observation.driveState='off';mock.observation.driveAt=new Date(Date.now()-181000).toISOString();mock.observation.capturedAt=new Date(Date.now()-3600000).toISOString()")
    action('start');assert btn.is_enabled() and camp.is_disabled() and wake.is_enabled()
    change("mock.observation.driveState='unknown';mock.observation.driveAt=null;rejectStart=true")
    action('start');btn.click();page.wait_for_function("document.querySelector('#message').textContent.includes('HTTP 403')");assert '4112' in page.locator('#message').inner_text();assert btn.is_enabled() and wake.is_enabled()
    change("rejectStart=false;mock.observation.driveState='off';mock.observation.driveAt=new Date().toISOString()")
    action('start');assert camp.is_enabled()
    # Unknown climate must not blindly start, use the separate wakeup path.
    change("mock.observation.state='unknown'");action('refresh');btn.click();action('start');assert page.evaluate('posts.at(-1).url')=='/api/vehicle/refresh'
    change('mock.controlsEnabled=false');assert btn.is_disabled() and wake.is_disabled() and camp.is_disabled();assert '唯讀' in page.locator('#modeNote').inner_text()
    change('mock.controlsEnabled=true;auth.hasTokens=false');assert btn.is_disabled() and wake.is_disabled()
    change('auth.hasTokens=true;mock.vehicleConfigured=false');assert btn.is_disabled() and wake.is_disabled()
    change('mock.vehicleConfigured=true;mock.busy=true;mock.camper.phase="read"');assert btn.is_disabled() and wake.is_disabled()
    assert not errors,errors
    print('PASS: V6.5 colors and pending lock; V6.3 live unknown/stale drive, missing telemetry, direct toggle, fresh running block, STOP/wakeup independence, API rejection display, camper gate, read-only/login/VIN/busy gates')
    b.close()
