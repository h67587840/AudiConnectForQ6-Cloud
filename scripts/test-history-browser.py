from pathlib import Path
from playwright.sync_api import sync_playwright
import re
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html=re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(p/'index.html').read_text())
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html);page.add_style_tag(content=(p/'site.css').read_text());page.evaluate('''()=>{window.historyCalls=0;window.historyMode='success';window.fetch=async(url)=>{if(url==='/api/history'){historyCalls++;await new Promise(r=>setTimeout(r,80));return {ok:historyMode!=='error',status:503,json:async()=>historyMode==='error'?{error:'network_error'}:historyMode==='empty'?[]:[{savedAt:'2026-12-01T00:00:00Z',observation:{battery:60,state:'off'},fields:[{id:'range',display:'350 km'}],complete:true}]}};return {ok:true,json:async()=>({csrf:'test',status:{mode:'live',controlsEnabled:false,vehicleConfigured:true,busy:false,recoveryRequired:false,observation:null,camper:{phase:'idle',active:false,cycles:0}},auth:{hasTokens:true,blocked:false},snapshot:null})}};Object.defineProperty(window,'localStorage',{value:{getItem:()=>null,setItem:()=>{}}})}''')
 for s in ['theme.js','app.js','tabs.js']:page.add_script_tag(content=(p/s).read_text())
 assert page.locator('[role=tab]').all_text_contents()==['車況與空調','車況重點','露營模式','行駛紀錄','停車與充電站','歷史紀錄']
 assert page.evaluate('historyCalls')==0;assert page.locator('#historyLoad').count()==0
 page.locator('#tab-history').click();page.wait_for_function("document.querySelector('#historyStatus').textContent.includes('已載入 1 筆')");assert page.locator('#historyRows tr').count()==1;assert page.locator('#historyChart').is_visible();assert '350 km' in page.locator('#historyRows').inner_text();assert page.evaluate('historyCalls')==1
 page.locator('#tab-history').click();page.wait_for_timeout(2200);assert page.evaluate('historyCalls')==1
 page.locator('#tab-vehicle').click();page.evaluate("historyMode='empty'");page.locator('#tab-history').click();page.wait_for_function("document.querySelector('#historyStatus').textContent==='尚無本機車況紀錄。'");assert page.locator('#historyTable').is_hidden();assert page.evaluate('historyCalls')==2
 page.locator('#tab-vehicle').click();page.evaluate("historyMode='error'");page.locator('#tab-vehicle').press('End');page.wait_for_function("document.querySelector('#historyStatus').textContent.includes('無法讀取本機紀錄')");assert page.evaluate('historyCalls')==3;assert page.locator('#historyChart').is_hidden()
 page.locator('#tab-guard').click();page.evaluate("historyMode='success'; location.hash='history'");page.wait_for_function("document.querySelector('#historyStatus').textContent.includes('已載入 1 筆')");assert page.evaluate('historyCalls')==4
 for width in [1280,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  for theme in ['white','dark','racing']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme)
 assert not errors,errors;b.close();print('PASS: tab order, auto loading, no duplicate/poll fetch, empty/error recovery, keyboard/hash, 9 responsive theme checks')
