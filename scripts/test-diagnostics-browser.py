from pathlib import Path
from playwright.sync_api import sync_playwright
import re,json
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html=re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(p/'index.html').read_text())
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html);page.add_style_tag(content=(p/'site.css').read_text());page.evaluate('''()=>{window.calls=[];window.diagMode='success';window.ready=true;window.fetch=async(url,opts)=>{calls.push({url,opts});if(url==='/api/diagnostics'){await new Promise(r=>setTimeout(r,50));return {ok:diagMode!=='error',status:409,json:async()=>diagMode==='error'?{error:'vehicle_busy'}:{mode:'Live',report:diagMode==='empty'?null:{capturedAt:'2026-12-01T06:00:00Z',requests:[{source:'selectivestatus',httpStatus:200,result:'returned',quotaHeaders:{'X-RateLimit-Remaining':'12'}},{source:'trip_short',httpStatus:429,result:'service_unavailable',quotaHeaders:{}}],jobs:[{name:'charging',result:'returned'},{name:'lvBattery',result:'not_returned'},{name:'readiness',result:'partial_error'}],fields:[{path:'/data/selectivestatus/charging/power',type:'number',coverage:'mapped'},{path:'/data/selectivestatus/lvBattery/state',type:'string',coverage:'unknown'},{path:'/data/selectivestatus/readiness/state',type:'boolean',coverage:'declared'}],structure:{selectivestatus:{charging:{power:'[number 已遮蔽]'}}},truncated:false}}}};return {ok:true,json:async()=>({csrf:'test-csrf',status:{mode:'live',controlsEnabled:false,vehicleConfigured:true,busy:false,recoveryRequired:false,observation:null,camper:{phase:'idle',active:false,cycles:0}},auth:{hasTokens:ready,blocked:false},snapshot:null})}};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}})}''')
 for s in ['theme.js','app.js','tabs.js','diagnostics.js']:
  page.add_script_tag(content=(p/s).read_text())
 page.wait_for_function("document.querySelector('#auth').textContent==='歡迎回來'")
 assert page.locator('[role=tab]').all_text_contents()[-2:]==['API 資料探索','歷史紀錄']
 assert page.evaluate("calls.filter(c=>c.url==='/api/diagnostics').length")==0
 page.locator('#tab-diagnostics').click();page.wait_for_selector('#diagContent',state='visible');assert page.locator('#diagFields tr').count()==1
 assert 'lvBattery' in page.locator('#diagFields').inner_text();assert 'X-RateLimit-Remaining: 12' in page.locator('#diagRequests').inner_text()
 assert page.evaluate("calls.find(c=>c.url==='/api/diagnostics').opts.headers['X-CSRF-Token']")=='test-csrf'
 page.locator('#diagFilter').select_option('all');assert page.locator('#diagFields tr').count()==3
 page.locator('#diagSearch').fill('readiness');assert page.locator('#diagFields tr').count()==1
 page.locator('#diagSearch').fill('');page.locator('#diagFilter').select_option('unknown')
 with page.expect_download() as d: page.locator('#diagExport').click()
 exported=json.loads(d.value.path().read_text());assert exported['structure']['selectivestatus']['charging']['power']=='[number 已遮蔽]'
 for width in [1280,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  for theme in ['white','dark','racing']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
 page.set_viewport_size({'width':1280,'height':900});page.evaluate("document.documentElement.dataset.theme='dark'")
 page.locator('#diagnostics').screenshot(path='/mnt/data/AudiConnect_v2.1.25_Diagnostics_Preview.png')
 page.locator('#tab-vehicle').click();assert page.locator('#diagFields tr').count()==0
 page.evaluate("diagMode='empty'");page.locator('#tab-diagnostics').click();page.wait_for_function("document.querySelector('#diagStatus').textContent.includes('尚無本次服務')")
 page.evaluate("diagMode='error'");page.locator('#diagReload').click();page.wait_for_function("document.querySelector('#diagStatus').textContent.includes('無法取得')")
 page.evaluate("diagMode='success'");page.locator('#diagReload').click();page.wait_for_selector('#diagContent',state='visible');page.evaluate('ready=false');page.wait_for_function("document.querySelector('#diagStatus').textContent.includes('請先完成 Audi 授權')");assert page.locator('#diagContent').is_hidden()
 assert not errors,errors;assert page.evaluate("calls.every(c=>['/api/status','/api/diagnostics','/api/vehicle/identity'].includes(c.url))")
 print('PASS: lazy load, CSRF, filter, search, quota, JSON download, leave/auth clearing, empty/error, 9 responsive checks');b.close()
