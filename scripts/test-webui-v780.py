"""Offline UI fixture, no vehicle connection; tests actual diagnostic JS and HTML."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import re, json, os
root=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html=(root/'index.html').read_text()
section=re.search(r'<section id="diagnostics".*?</section>',html,re.S).group().replace(' tabindex="0" hidden',' tabindex="0"',1)
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);p=b.new_page(viewport={'width':390,'height':844});errors=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
 p.set_content('<div id="auth"></div>'+section)
 p.add_script_tag(content='''const $=id=>document.getElementById(id),text=(id,v)=>$(id).textContent=v,date=v=>v,msg=v=>v;let status={mode:'live',vehicleConfigured:true,busy:false},authState={hasTokens:true,blocked:false};const calls=[],probes={};let fail=false;async function api(path,body){calls.push({path,body});if(path==='/api/diagnostics')return {report:null,commands:[],driveProbes:probes};if(fail)throw new Error('probe_cooldown');const on=body.label==='on';probes[body.label]={label:body.label,at:on?'2026-12-09T08:34:00Z':'2026-12-09T08:35:00Z',jobs:[{job:'ignition',httpStatus:on?200:207,result:'returned'}],report:{accessEvidence:{userCapabilitiesReturned:true},capabilities:[{index:0,service:'ignition',status:[2],userDisablingAllowed:false},{index:1,service:null,status:[]}],accessRequests:[],driveEvidence:{'ignition/ignitionStatus/value/ignitionOn':on,'ignition/ignitionStatus/value/carCapturedTimestamp':on?'2026-12-09T08:34:00Z':'2026-12-09T08:35:00Z'},fields:[]}};return {driveProbes:structuredClone(probes)};}''')
 p.add_script_tag(content=(root/'diagnostics.js').read_text());p.wait_for_function("!document.getElementById('diagContent').hidden")
 p.locator('#diagProbeOn').click();p.wait_for_function("document.getElementById('diagProbeStatus').textContent.includes('2026-12-09T08:34:00Z')")
 assert p.locator('#diagCaps tr').count()==2
 p.locator('#diagProbeOff').click();p.wait_for_function("document.getElementById('diagProbeStatus').textContent.includes('2026-12-09T08:35:00Z')")
 diff=json.loads(p.locator('#diagProbeDiff').inner_text());assert len(diff['changed'])==1 and diff['changed'][0]['on'] is True and diff['changed'][0]['off'] is False
 assert p.locator('#diagProbeJobs tr').count()==1
 p.locator('#diagReload').click();p.wait_for_function("!document.getElementById('diagContent').hidden");assert 'ignitionOn' in p.locator('#diagProbeDiff').inner_text()
 p.evaluate('fail=true');p.locator('#diagProbeOn').click();p.wait_for_function("document.getElementById('diagProbeStatus').textContent.includes('15 秒')")
 assert not p.locator('#diagProbeOn').is_disabled()
 assert p.evaluate("calls.filter(c=>c.path==='/api/diagnostics/drive-probe').every(c=>c.body.confirmed===true&&['on','off'].includes(c.body.label))")
 assert not errors,errors
 b.close();print('PASS: no initial report, ON/OFF snapshot comparison, capability rows, reload, cooldown, explicit confirmation')
