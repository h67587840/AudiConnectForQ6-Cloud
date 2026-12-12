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
    panel=page.locator('#climateCommandPanel');result=page.locator('#climateCommandResult');cloud=page.locator('#climateCloudResult');detail=page.locator('#climateConfirmDetail')
    action('start');assert panel.is_hidden()
    recovery=page.locator('#climateRecoveryStop');hint=page.locator('#climateShortcutHint');metric=page.locator('#climateState')
    assert metric.inner_text()=='已關閉' and btn.inner_text()=='開啟空調' and btn.is_enabled() and recovery.is_hidden()
    btn.click();action('stop');assert metric.inner_text()=='運作中' and btn.inner_text()=='關閉空調' and btn.is_enabled()
    btn.click();action('start');assert metric.inner_text()=='已關閉' and btn.inner_text()=='開啟空調'
    assert page.evaluate('posts.map(p=>p.url)')==['/api/vehicle/start','/api/vehicle/stop']
    change("mock.recoveryRequired=true;mock.busy=true;mock.camper.phase='wait_final_stop'")
    assert btn.inner_text()=='開啟空調' and btn.is_disabled() and recovery.is_disabled() and hint.is_visible()
    change("mock.busy=false;mock.camper.phase='unconfirmed';mock.climateCommand={command:'stop',result:'vehicle_unconfirmed',cloudState:'in_progress',polls:21}")
    assert btn.inner_text()=='開啟空調' and btn.is_enabled() and recovery.is_enabled()
    recovery.click();page.wait_for_function('posts.length===3');assert page.evaluate('posts.at(-1).url')=='/api/vehicle/stop';assert page.evaluate('confirms.length')==1
    page.wait_for_timeout(100)
    change("mock.recoveryRequired=false;mock.camper.phase='idle';mock.climateCommand.result='vehicle_state_reconciled'")
    assert btn.inner_text()=='開啟空調' and btn.is_enabled() and recovery.is_hidden()
    change("mock.camper.active=true;mock.busy=true;mock.camper.phase='running';mock.observation.state='off'")
    assert btn.inner_text()=='開啟空調' and btn.is_disabled() and recovery.is_hidden()
    change("mock.observation.state='on'");assert btn.inner_text()=='關閉空調' and btn.is_enabled()
    change("mock.camper.active=false;mock.busy=false;mock.camper.phase='idle';mock.observation.state='unknown'")
    assert metric.inner_text()=='未知' and btn.inner_text()=='確認空調狀態' and btn.get_attribute('data-action')=='refresh'
    change("mock.observation.state='on';auth.hasTokens=false")
    assert metric.inner_text()=='未知' and btn.inner_text()=='確認空調狀態' and btn.is_disabled() and recovery.is_hidden()
    assert not errors,errors
    print('PASS: V6.7 consistent labels and actual API routing, independent explicit recovery, busy/camper gates, unknown and unauthorized state')
    b.close()
