// Minimal DOM harness: validates client-side state & API requests, not visual rendering or backend.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {webcrypto} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=path.join(path.dirname(fileURLToPath(import.meta.url)),'../AudiConnect.Web/wwwroot');
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
class El {
 constructor(tag='div'){this.tag=tag;this.children=[];this.textContent='';this.dataset={};this.attributes={};this.value='';this.checked=false;this.hidden=false;this.disabled=false;this.open=false;}
 append(...items){for(const e of items){e.parentElement=this;this.children.push(e)}} replaceChildren(...items){for(const e of this.children)e.parentElement=null;this.children=[];this.append(...items)} remove(){const p=this.parentElement;if(p){p.children=p.children.filter(e=>e!==this);this.parentElement=null;}}
 querySelectorAll(selector){let found=[];for(const e of this.children){if(selector==='details[open]'&&e.tag==='details'&&e.open)found.push(e);found.push(...e.querySelectorAll(selector));}return found;}
 showModal(){this.open=true} close(){this.open=false}
 setAttribute(k,v){this.attributes[k]=v} getAttribute(k){return this.attributes[k]} removeAttribute(k){delete this.attributes[k]} closest(){return this.parentElement??this} addEventListener(){}
}
const els=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(x=>[x[1],new El()]));els.parking.hidden=true;els.hours.value='2';els.threshold.value='30';els.protect.checked=true;
let now=new Date().toISOString();const state={mode:'live',controlsEnabled:false,vehicleConfigured:true,busy:false,recoveryRequired:false,observation:null,camper:{sessionId:null,phase:'idle',active:false,totalMinutes:0,minBatteryPercent:null,cycles:0,remainingSeconds:0,nextCheckAt:null,reason:null,cleanupError:null,stopConfirmed:false,roundRemainingSeconds:null}};
const auth={hasTokens:true,blocked:false};let snapshot=null,operationState='running',postMode='ok',lookupFails=false,partial=false;
let pendingPost=null,postCount=0,requestId=null;const requests=[];
const makeResponse=(body,code=200)=>({ok:code>=200&&code<300,status:code,json:async()=>body});
let timerId=0;const timers=new Map();let clock=Date.now();
class TestDate extends Date {static now(){return clock;}}
function advance(ms){clock+=ms;for(const [id,t] of [...timers])if(t.at<=clock){timers.delete(id);t.fn();}}
const context=vm.createContext({document:{getElementById:id=>els[id],createElement:tag=>new El(tag)},console,crypto:webcrypto,Date:TestDate,Math,Number,JSON,setInterval:()=>{},setTimeout:(fn,ms)=>{const id=++timerId;timers.set(id,{fn,at:clock+ms});return id;},clearTimeout:id=>timers.delete(id),confirm:()=>true,fetch:async(url,options)=>{
 requests.push(url);
 if(url==='/api/status')return makeResponse({csrf:'synthetic-csrf',status:state,auth,snapshot});
 if(url==='/api/vehicle/read'){postCount++;requestId=JSON.parse(options.body).requestId;if(postMode==='delayed')await new Promise(resolve=>pendingPost=resolve);if(postMode==='lost')throw new Error('offline');if(postMode==='reject')return makeResponse({error:'vehicle_busy'},409);return makeResponse({id:requestId,state:'running'},202);}
 if(url.startsWith('/api/operations/')){assert.equal(url.split('/').pop(),requestId);if(lookupFails)return makeResponse({},404);return makeResponse({id:requestId,command:'read',state:operationState,error:operationState==='failed'?'authorization_blocked':null,createdAt:now});}
 throw new Error('unexpected request '+url);
}});
vm.runInContext(fs.readFileSync(path.join(root,'app.js'),'utf8'),context);
const run=code=>vm.runInContext(code,context);const settle=()=>new Promise(resolve=>setImmediate(resolve));const refresh=async()=>{await settle();await run('update()');};
const close=()=>els.readProgressDone.onclick();
const check=()=>run('checkReadProgress()');
await refresh();
postMode='delayed';const promise=run("command('/api/vehicle/read')");await settle();assert.equal(els.readProgress.open,true);assert.equal(els.readProgressState.textContent,'準備讀取車況');assert.equal(els.readProgressBar.hidden,false);pendingPost();await promise;assert.equal(els.readProgressState.textContent,'正在讀取車況');assert.equal(postCount,1);console.log('PASS: modal opens immediately and follows actual running response');
close();assert.equal(els.readProgress.open,false);assert.equal(els['quick-label-read'].textContent,'查看讀取進度');await run("command('/api/vehicle/read')");assert.equal(els.readProgress.open,true);assert.equal(postCount,1);console.log('PASS: background tracking and reopen without another POST');
snapshot={savedAt:new Date(Date.now()+1000).toISOString(),fields:[],complete:false,errors:['test']};operationState='succeeded';await check();assert.equal(els.readProgressState.textContent,'車況未完成讀取');assert.equal(els.message.textContent,'車況未完成讀取');assert.match(els.readProgressDetail.textContent,/部分車況/);assert.equal(els.readProgressBar.hidden,true);assert.match(els.queryAt.textContent,/上次查詢/);close();console.log('PASS: actual success, partial data warning, dashboard refresh');
postMode='ok';operationState='failed';await run("command('/api/vehicle/read')");assert.equal(els.readProgressState.textContent,'車況未完成讀取');assert.match(els.readProgressDetail.textContent,/重新登入/);close();console.log('PASS: backend failure is not reported as success');
postMode='lost';operationState='running';lookupFails=true;await run("command('/api/vehicle/read')");assert.equal(els.readProgressState.textContent,'正在確認讀取結果');const count=postCount;lookupFails=false;await check();assert.equal(els.readProgressState.textContent,'正在讀取車況');operationState='outcome_unknown';await check();assert.equal(els.readProgressState.textContent,'車況未完成讀取');assert.equal(postCount,count);close();console.log('PASS: lost POST reply reconciled by same ID; unknown state displayed');
postMode='reject';await run("command('/api/vehicle/read')");assert.equal(els.readProgressState.textContent,'車況未完成讀取');assert.match(els.readProgressDetail.textContent,/有操作進行中/);close();console.log('PASS: explicit rejection displayed');
postMode='ok';operationState='running';await run("command('/api/vehicle/read')");run('readTracking.checkFrom=Date.now()-121000');await check();assert.equal(els.readProgressState.textContent,'尚未確認讀取結果');assert.equal(els.readProgressRetry.hidden,false);const n=postCount;els.readProgressRetry.onclick();await settle();assert.equal(els.readProgressState.textContent,'正在讀取車況');assert.equal(postCount,n);run('readTracking.checkFrom=Date.now()-121000');await check();els.readProgressForget.onclick();assert.equal(els.readProgress.open,false);assert.equal(els['quick-label-read'].textContent,'讀取車況');assert.equal(postCount,n);console.log('PASS: bounded automatic tracking, manual original-ID retry and explicit discard');

// Auto close is only for a confirmed complete read, with no new vehicle request.
const coreFields=[{id:'battery',number:47,display:'47 %'},{id:'range',number:229,display:'229 km'},{id:'door_lock',display:'已上鎖'},{id:'climate',display:'已關閉'},...['左前','右前','左後','右後'].map(label=>({id:'doors',label:label+' 門蓋狀態',display:'已關閉、已上鎖'}))].map(f=>({...f,quality:'ok',capturedAt:new Date(Date.now()-3600000).toISOString()}));
const coreSnapshot={...snapshot,complete:false,fields:coreFields,observation:{battery:47,state:'off'},errors:['lvBattery:not_returned','oilLevel:not_returned','charging:partial_error']};
context.coreSnapshot=coreSnapshot;
assert.equal(run('assessCoreRead(coreSnapshot).ok'),true);
assert.equal(run("assessCoreRead({...coreSnapshot,fields:coreSnapshot.fields.filter(f=>f.id!=='range')}).ok"),false);
assert.equal(run("assessCoreRead({...coreSnapshot,fields:coreSnapshot.fields.map(f=>f.id==='climate'?{...f,quality:'conflict'}:f)}).ok"),false);
assert.equal(run("assessCoreRead({...coreSnapshot,fields:coreSnapshot.fields.filter(f=>f.label!=='左前 門蓋狀態')}).ok"),false);
assert.equal(run("assessCoreRead({...coreSnapshot,errors:['selectivestatus:network_error']}).ok"),false);
assert.equal(run("assessCoreRead({...coreSnapshot,observation:{battery:null,state:'off'}}).ok"),false);
console.log('PASS: valid core data despite optional errors and stale timestamps; missing, conflicting or failed core data rejected');
snapshot=coreSnapshot;
operationState='running';await run("command('/api/vehicle/read')");advance(6000);assert.equal(els.readProgress.open,true);assert.equal(timers.size,0);
operationState='succeeded';await check();assert.equal(els.message.textContent,'車況讀取完成');assert.match(els.readProgressDetail.textContent,/3 個未回報或錯誤項目/);assert.match(els.readProgressDone.textContent,/5 秒後關閉/);const completedPosts=postCount;
advance(3000);run('renderReadCloseCountdown()');assert.match(els.readProgressDone.textContent,/2 秒後關閉/);advance(1999);assert.equal(els.readProgress.open,true);advance(1);assert.equal(els.readProgress.open,false);assert.equal(postCount,completedPosts);console.log('PASS: success countdown and exact five-second auto-close; running remains open');
operationState='succeeded';await run("command('/api/vehicle/read')");assert.equal(timers.size,1);close();assert.equal(timers.size,0);operationState='running';await run("command('/api/vehicle/read')");advance(5000);assert.equal(els.readProgress.open,true);console.log('PASS: manual close cancels timer; old timer cannot close new operation');
operationState='failed';await check();advance(6000);assert.equal(els.readProgress.open,true);assert.equal(timers.size,0);close();operationState='outcome_unknown';await run("command('/api/vehicle/read')");advance(6000);assert.equal(els.readProgress.open,true);assert.equal(timers.size,0);close();console.log('PASS: failures and unknown results remain visible');
operationState='running';await run("command('/api/vehicle/read')");close();operationState='succeeded';await check();assert.equal(els.readProgress.open,false);assert.equal(timers.size,0);console.log('PASS: background completion does not open dialog or schedule a close');
