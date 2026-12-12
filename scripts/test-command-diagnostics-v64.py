from pathlib import Path
from playwright.sync_api import sync_playwright
import json
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
with sync_playwright() as w:
    b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    page=b.new_page(accept_downloads=True); page.set_default_timeout(4000); errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content('''<div id="auth"></div><section id="diagnostics"><div id="diagStatus"></div><button id="diagReload">Reload</button><div id="diagContent" hidden><div id="diagSummary"></div><table><tbody id="diagRequests"></tbody></table><div id="diagJobs"></div><select id="diagFilter"><option value="all">All</option></select><input id="diagSearch"><table><tbody id="diagFields"></tbody></table><div id="diagCount"></div><pre id="diagJson"></pre><pre id="diagDrive"></pre><pre id="diagCommands"></pre><button id="diagExport">Export</button></div></section>''')
    page.add_script_tag(content='''const $=id=>document.getElementById(id),text=(id,v)=>{$(id).textContent=v},date=v=>v,msg=v=>v;let status={mode:'live',vehicleConfigured:true},authState={hasTokens:true,blocked:false};let diagResponse={report:null,commands:[{command:'start',bodyMode:'reported_settings',httpStatus:202,result:'failed',audiCode:'E:CV.PA.31',correlation:'A1B2C3D4E5F6',polls:3,pendingHttpStatus:200}]};const api=async()=>diagResponse;''')
    page.add_script_tag(content=(p/'diagnostics.js').read_text())
    page.wait_for_selector('#diagContent',state='visible');assert 'E:CV.PA.31' in page.locator('#diagCommands').inner_text()
    assert '下方為指令紀錄' in page.locator('#diagStatus').inner_text()
    with page.expect_download() as d:page.locator('#diagExport').click()
    data=json.loads(d.value.path().read_text());assert data['commands'][0]['result']=='failed'
    page.evaluate("diagResponse={report:{capturedAt:'2026-12-03T02:00:00Z',structure:{climate:{state:'[string 已遮蔽]'}}},commands:diagResponse.commands}");page.locator('#diagReload').click();page.wait_for_function("document.querySelector('#diagStatus').textContent.includes('最近完整讀取流程')");assert 'E:CV.PA.31' in page.locator('#diagCommands').inner_text()
    page.evaluate("document.querySelector('#diagnostics').hidden=true");page.wait_for_function("document.querySelector('#diagCommands').textContent==='' ");assert not errors,errors
    print('PASS: command-only diagnostics, mixed diagnostics, sanitized export, clear on leave');b.close()
