from pathlib import Path
from playwright.sync_api import sync_playwright
import re,json,os
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
section=re.search(r'<section id="diagnostics".*?</section>',(root/'index.html').read_text(),re.S).group().replace(' tabindex="0" hidden',' tabindex="0"',1)
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);p=b.new_page(accept_downloads=True);errors=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
 p.set_content('<div id="auth"></div>'+section)
 p.add_script_tag(content='''const $=id=>document.getElementById(id),text=(id,v)=>$(id).textContent=v,date=v=>v,msg=v=>v;let status={mode:'live',vehicleConfigured:true,busy:false},authState={hasTokens:true,blocked:false};let raw={active:false,count:0,bytes:0},calls=[];const original='{"id":"unknown-service","value":true,"error":{"info":"Not Found","group":2}}';async function api(path,body){calls.push({path,body});if(path==='/api/diagnostics')return {report:null,commands:[],driveProbes:{},rawCapture:raw};if(path!=='/api/diagnostics/raw')throw new Error('unexpected');switch(body.action){case 'start':raw={active:true,count:0,bytes:0};break;case 'stop':raw={active:false,count:1,bytes:original.length,stopReason:'user_stopped'};break;case 'clear':raw={active:false,count:0,bytes:0};break;case 'export':return {capture:raw,responses:[{source:'drive-probe/on/selectivestatus?jobs=parkingBrake',httpStatus:207,bodyText:original}]};}return {rawCapture:raw};}''')
 p.add_script_tag(content=(root/'diagnostics.js').read_text());p.wait_for_function("!document.getElementById('diagContent').hidden")
 p.locator('#diagRawStart').click();p.wait_for_function("document.getElementById('diagRawStatus').textContent.includes('擷取中')")
 p.locator('#diagRawStop').click();p.wait_for_function("document.getElementById('diagRawStatus').textContent.includes('已停止')")
 with p.expect_download() as d:p.locator('#diagRawExport').click()
 dl=d.value; assert dl.suggested_filename=='audi-api-raw-private.json'; data=json.loads(Path(dl.path()).read_text());assert json.loads(data['responses'][0]['bodyText'])=={'id':'unknown-service','value':True,'error':{'info':'Not Found','group':2}}
 p.locator('#diagRawClear').click();p.wait_for_function("document.getElementById('diagRawStatus').textContent.includes('0 筆')")
 assert p.evaluate("calls.filter(c=>c.path==='/api/diagnostics/raw').map(c=>c.body.action).join(',')")=='start,stop,export,clear'
 assert not errors,errors
 b.close();print('PASS: raw session start, stop, exact raw JSON download, clear, original fields and error values preserved in mocked response')
