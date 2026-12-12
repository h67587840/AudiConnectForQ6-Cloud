from pathlib import Path
from playwright.sync_api import sync_playwright
import re
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html=re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(p/'index.html').read_text())
with sync_playwright() as w:
    b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    page=b.new_page(viewport={'width':1280,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html);page.add_style_tag(content=(p/'site.css').read_text())
    page.evaluate('''()=>{window.posts=[];window.confirms=[];window.rejectStart=false;window.accept=true;window.confirm=(s)=>{confirms.push(s);return accept};window.mock={mode:'live',driveMappingConfigured:false,controlsEnabled:true,vehicleConfigured:true,busy:false,recoveryRequired:false,observation:{state:'off',capturedAt:new Date().toISOString(),driveState:'unknown',driveAt:null},camper:{phase:'idle',active:false,cycles:0}};window.auth={hasTokens:true,blocked:false};window.result={state:'succeeded'};window.fetch=async(url,opts)=>{if(opts?.method==='POST'){const body=JSON.parse(opts.body);posts.push({url,body});result={state:'succeeded'};if(url.endsWith('/start')){if(rejectStart)result={state:'failed',error:'request_rejected|HTTP 403|Audi 4112'};else mock.observation.state='on';}if(url.endsWith('/stop')||url.endsWith('/refresh'))mock.observation.state='off';return {ok:true,json:async()=>({id:body.requestId,state:'running'})};}if(url.startsWith('/api/operations/'))return {ok:true,json:async()=>result};return {ok:true,json:async()=>({csrf:'test',status:mock,auth,snapshot:null})};}}''')
    page.add_script_tag(content=(p/'app.js').read_text());btn=page.locator('#quick-climate');wake=page.locator('#quick-refresh');camp=page.locator('#camperStart')
    def action(a):page.wait_for_function('(a)=>document.querySelector("#quick-climate").dataset.action===a',arg=a)
    def change(js):page.evaluate(js+';update()');page.wait_for_timeout(50)
    panel=page.locator('#climateCommandPanel');result=page.locator('#climateCommandResult');cloud=page.locator('#climateCloudResult');detail=page.locator('#climateConfirmDetail')
    action('start');assert panel.is_hidden()
    recovery=page.locator('#climateRecoveryStop');hint=page.locator('#climateShortcutHint');metric=page.locator('#climateState')
    assert metric.inner_text()=='已關閉' and btn.inner_text()=='開啟空調' and btn.is_enabled() and recovery.is_hidden()
    btn.click();action('stop');assert metric.inner_text()=='運作中' and btn.inner_text()=='關閉空調' and btn.is_enabled()
    btn.click();action('start');assert metric.inner_text()=='已關閉' and btn.inner_text()=='開啟空調'
    assert page.evaluate('posts.map(p=>p.url)')==['/api/vehicle/start','/api/vehicle/stop']
    # Same OFF timestamp as before, previous STOP finished without confirmation.
    change("mock.recoveryRequired=true;mock.busy=true;mock.camper.phase='wait_final_stop';mock.observation.capturedAt=new Date(Date.now()-240000).toISOString();mock.observation.driveState='off';mock.observation.driveAt=new Date().toISOString()")
    assert btn.is_disabled() and btn.inner_text()=='開啟空調'
    change("mock.busy=false;mock.camper.phase='unconfirmed';mock.climateCommand={command:'stop',result:'vehicle_unconfirmed',cloudState:'in_progress',polls:21}")
    assert btn.is_enabled() and btn.inner_text()=='開啟空調' and recovery.is_enabled() and hint.is_visible()
    assert '仍可手動' in hint.inner_text() and page.locator('#camperStart').is_disabled()
    page.mouse.move(0,0);page.wait_for_timeout(350);assert btn.evaluate('(b)=>getComputedStyle(b).backgroundColor')=='rgb(21, 128, 61)',btn.evaluate('(b)=>getComputedStyle(b).backgroundColor')
    # A repeated successful read returning the exact same OFF must not re-lock the shortcut.
    previous=page.evaluate('mock.observation.capturedAt');change("mock.busy=true;mock.camper.phase='read'");assert btn.is_disabled()
    change("mock.busy=false;mock.camper.phase='idle'");assert btn.is_enabled() and page.evaluate('mock.observation.capturedAt')==previous
    # User cancellation sends nothing; acknowledgement sends START, never STOP.
    change('accept=false');btn.click();assert page.evaluate('posts.length')==2 and page.evaluate('confirms.length')==1
    change('accept=true');btn.click();action('stop');assert page.evaluate('posts.length')==3 and page.evaluate('posts.at(-1).url')=='/api/vehicle/start' and page.evaluate('confirms.length')==2
    change("mock.observation.state='off';mock.observation.driveState='on';mock.observation.driveAt=new Date().toISOString()")
    assert btn.is_disabled() and btn.get_attribute('data-action')=='blocked'
    change("mock.observation.driveState='unknown';mock.observation.driveAt=null;mock.camper.active=true;mock.busy=true;mock.camper.phase='running'")
    assert btn.is_disabled() and recovery.is_hidden()
    change("mock.camper.active=false;mock.busy=false;mock.camper.phase='idle';mock.recoveryRequired=false")
    assert btn.is_enabled() and hint.is_hidden() and recovery.is_hidden()
    change('mock.controlsEnabled=false');assert btn.is_disabled()
    change('mock.controlsEnabled=true;auth.hasTokens=false');assert btn.is_disabled()
    assert not errors,errors
    print('PASS: V6.8 stale OFF after uncertain STOP, read completion, green button, acknowledgement cancel/START routing, camper/busy/drive/auth/read-only protections')
    b.close()
