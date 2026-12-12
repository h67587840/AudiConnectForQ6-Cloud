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
    # Replay the reported 21-poll result (simulated status endpoint, no real Audi connection).
    change("""mock.busy=true;mock.recoveryRequired=true;mock.camper.phase='wait_final_stop';mock.observation.state='off';mock.observation.capturedAt=new Date(Date.now()-240000).toISOString();mock.climateCommand={command:'stop',result:'confirming',cloudState:'in_progress',polls:21,httpStatus:200,lastPoll:{climateState:'off',capturedAt:mock.observation.capturedAt,confirmation:{reason:'timestamp_not_after_command'}}}""")
    assert panel.is_visible() and '確認中' in result.inner_text() and '第 21 次查詢' in cloud.inner_text()
    assert 'OFF' in detail.inner_text() and '不晚於本次指令' in detail.inner_text()
    assert page.locator('#climateState').inner_text()=='已關閉' and '超過 3 分鐘' in page.locator('#climateDetail').inner_text()
    assert btn.is_disabled() and btn.inner_text()=='開啟空調'
    change("mock.busy=false;mock.camper.phase='unconfirmed';mock.climateCommand.result='vehicle_unconfirmed'")
    assert '結果未確認（非失敗）' in result.inner_text() and '勿重複送出' in detail.inner_text()
    assert wake.is_enabled() and btn.get_attribute('data-action')=='start' and btn.is_enabled() and page.locator('#climateRecoveryStop').is_enabled()
    # A later fresh OFF clears recovery in backend status, but does not rewrite the old cloud outcome.
    change("mock.recoveryRequired=false;mock.climateCommand.result='vehicle_state_reconciled';mock.climateCommand.reconciledCapturedAt=new Date().toISOString();mock.observation.capturedAt=mock.climateCommand.reconciledCapturedAt")
    action('start');assert btn.is_enabled() and '原指令未確認' in result.inner_text() and '後續 OFF 回報' in detail.inner_text() and '處理中' in cloud.inner_text()
    change("mock.climateCommand.result='vehicle_confirmed';mock.climateCommand.cloudState='successful';mock.climateCommand.lastPoll.confirmation.reason='confirmed'")
    assert '車端確認完成' in result.inner_text() and '原廠回報成功' in cloud.inner_text()
    change("mock.climateCommand.result='failed';mock.climateCommand.cloudState='failed';mock.climateCommand.audiCode='E:CV.PA.31'")
    assert '執行失敗' in result.inner_text() and 'E:CV.PA.31' in cloud.inner_text()
    change('auth.hasTokens=false');assert panel.is_hidden()
    assert not errors,errors
    print('PASS: V6.6 21 repeated OFF polls, old timestamp label, pending lock, timeout distinct from failure, later reconciliation without changing cloud outcome, explicit failure, unauthorized hidden')
    b.close()
