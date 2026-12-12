'use strict';
(()=>{
const $=id=>document.getElementById(id), put=(id,v)=>{const node=$(id);if(node)node.textContent=v;}, num=n=>typeof n==='number'&&Number.isFinite(n), fresh=t=>Number.isFinite(Date.parse(t))&&Date.parse(t)<=Date.now()&&Date.now()-Date.parse(t)<=1800000, stamp=t=>fresh(t)?new Date(t).toLocaleString('zh-TW',{timeZone:'Asia/Taipei',hour12:false}):'未取得新鮮回報';
let ctx=null,armed=false,autoArmPending=true,scope=null,previous=new Map(),lastResponse=0;
let campPrevious=null;
function campLog(message){const li=document.createElement("li");li.textContent=new Date().toLocaleString("zh-TW",{timeZone:"Asia/Taipei",hour12:false})+" · "+message;$("camp3Log").prepend(li);while($("camp3Log").children.length>100)$("camp3Log").lastChild.remove();}
function campingDetails(c,authorized,b,remaining,cap,load,threshold,display){
 put("camp3Threshold",num(threshold)&&threshold>=0&&threshold<=100?threshold+"%":threshold===null?"未啟用":"—");put("camp3Load",num(load)&&load>=.1&&load<=20?load.toFixed(1)+" kW（"+(Math.abs(load-1.2)<1e-9?"預設":"自訂")+"）":"—");
 const valid=b!==null&&num(cap)&&cap>=1&&cap<=200&&num(load)&&load>=.1&&load<=20&&remaining!==null;
 const projected=valid?Math.max(0,b-remaining/3600*load/cap*100):null;put("camp3EndSoc",projected===null?"—":projected.toFixed(1)+"%（假設持續耗電）");
 const phases={idle:"待機",preflight:"準備中",wait_start:"等待啟動確認",wait_refresh:"等待車況確認",running:"運作中（服務回報）",waiting_expiry:"等待本輪到期",renewing:"接續中",camper_manual_read:"讀取車況",camper_manual_restart:"重啟空調",camper_round_update:"更新空調時間",camper_renew_stop:"接續中：等待 OFF",camper_renew_start:"接續中：等待 ON",stopping:"停止中",wait_final_stop:"等待關閉確認",error:"操作異常"};
 put("camp3Renew",authorized?(phases[c?.phase]||"待確認"):"服務或授權待確認");$("camp3Renew").dataset.phase=authorized?(c?.phase||"unknown"):"unknown";
 if(!authorized){if(campPrevious)campLog("服務或授權無法確認");campPrevious=null;return;}
 if(!c)return;const next={session:c.sessionId,phase:c.phase,cycles:c.cycles,reason:c.reason,stop:c.stopConfirmed};const prev=campPrevious;
 if(!prev||prev.session!==next.session){if(c.active)campLog("取得露營會話 · "+(phases[c.phase]||c.phase));}else{if(prev.phase!==next.phase)campLog("階段："+(phases[c.phase]||c.phase));if(num(next.cycles)&&num(prev.cycles)&&next.cycles>prev.cycles)campLog("已確認運作次數："+next.cycles);if(next.reason&&next.reason!==prev.reason)campLog("停止原因："+next.reason);if(next.stop&&!prev.stop)campLog("服務回報空調已確認 OFF");}campPrevious=next;
}

function field(id,label){const rows=(ctx?.snapshot?.fields||[]).filter(f=>f.id===id&&(!label||label.includes(f.label))).sort((a,b)=>(Date.parse(b.capturedAt)||0)-(Date.parse(a.capturedAt)||0));const f=rows[0];return f&&fresh(f.capturedAt)&&f.quality==='ok'&&rows.filter(r=>r.capturedAt===f.capturedAt).every(r=>r.quality==='ok'&&r.display===f.display)?f:null;}
function event(message){const li=document.createElement('li');li.textContent=new Date().toLocaleString('zh-TW',{timeZone:'Asia/Taipei',hour12:false})+' · '+message;$('v3GuardLog').prepend(li);while($('v3GuardLog').children.length>100)$('v3GuardLog').lastChild.remove();}
function stop(message){if(armed)event(message);armed=false;previous.clear();}
// Twenty independent 5% cells; no additional vehicle requests.
const socGauge=$('v3SocGauge'),socCells=Array.from(socGauge.querySelectorAll('[data-soc-cell]'));
function renderSocGauge(value,isFresh){
 const known=num(value)&&value>=0&&value<=100;
 socGauge.dataset.state=known?(isFresh?'fresh':'stale'):'unknown';
 socGauge.setAttribute('aria-label',known?'剩餘電量：'+value.toFixed(1).replace(/\.0$/,'')+'%'+(isFresh?'':'（較舊資料）'):'剩餘電量：尚無有效車端回報');
 socCells.forEach((cell,i)=>{
  const ratio=known?Math.min(1,Math.max(0,(value-i*5)/5)):0;
  cell.setAttribute('width',String(13*ratio));
 });
}
// Charging display is driven only by the existing authorized snapshot, not by an extra request.
function energyReport(id,authorized){
 const rows=authorized?(ctx?.snapshot?.fields||[]).filter(f=>f.id===id):[];
 const dateOf=f=>Number.isFinite(Date.parse(f.capturedAt))?Date.parse(f.capturedAt):-Infinity;
 const latest=rows.reduce((a,f)=>!a||dateOf(f)>=dateOf(a)?f:a,null);
 if(!latest)return {valid:false,live:false,value:'—',meta:'尚無車端回報'};
 const t=dateOf(latest),same=rows.filter(f=>dateOf(f)===t);
 const valid=latest.quality==='ok'&&typeof latest.display==='string'&&latest.display.trim()!==''&&Number.isFinite(t)&&t<=Date.now()&&same.every(f=>f.quality==='ok'&&f.display===latest.display);
 return {valid,live:valid&&fresh(latest.capturedAt),value:valid?latest.display:'—',meta:valid?'車端 '+new Date(t).toLocaleString('zh-TW',{timeZone:'Asia/Taipei',hour12:false})+' · '+(fresh(latest.capturedAt)?'30 分鐘內回報':'較舊資料'):'回報無效或不一致',recent:Number.isFinite(t)&&t<=Date.now()&&Date.now()-t<=1800000};
}
function renderCharging(authorized){
 const charging=energyReport('charging',authorized),plug=energyReport('plug',authorized);
 const c=charging.live?charging.value:null,p=plug.live?plug.value:null;
 let state='unknown',label='充電狀態待確認';
 if(c==='充電中'&&(p==='未連接'||(plug.recent&&!plug.valid))){state='conflict';label='充電回報不一致，待確認';}
 else if(c==='充電中'){state='active';label='車端回報充電中';}
 else if(p==='已連接'){state='connected';label=c?c+' · 已接線':'已接線 · 充電待確認';}
 else if(p==='未連接'){state='disconnected';label='充電線未連接';}
 else if(c){label=c+' · 充電線待確認';}
 const scene=$('energyChargeScene'),status=$('energyChargeStatus');scene.dataset.state=state;status.dataset.state=state;const soc=$('v3SocGauge');soc.parentElement.dataset.charging=String(state==='active');const kind=energyReport('charge_type',authorized),type=$('v764EnergyType'),code=state==='active'&&kind.live?({'交流 AC':'AC','直流 DC':'DC','AC':'AC','DC':'DC'}[kind.value]):null;type.hidden=!code;if(code){type.textContent=code;type.dataset.type=code;}
 if(status.textContent!==label)status.textContent=label;
 put('energySceneDesc',label+'；車圖與充電樁為示意。');
 put('energyChargeMeta',authorized?'充電狀態：'+charging.meta+' ｜ 充電線：'+plug.meta:'授權或本機服務待確認，動畫已停止');
 for(const [id,target] of [['range','v3Range'],['charge_power','v3Charge'],['target_soc','v3Target'],['charge_remaining','v45Remaining'],['plug','v45Plug']]){const f=energyReport(id,authorized);let value=f.value;if(id==='charge_remaining'&&f.valid){const raw=(ctx.snapshot?.fields||[]).filter(x=>x.id===id&&x.quality==='ok').sort((a,b)=>Date.parse(b.capturedAt)-Date.parse(a.capturedAt))[0];if(raw&&num(raw.number)&&raw.number>=0){const m=Math.ceil(raw.number);value=Math.floor(m/60)+' 小時 '+m%60+' 分鐘';}}put(target,value);put(target+'Meta',f.meta);}
}
function render(){if(!ctx)return;const authorized=ctx.authorized&&Date.now()-lastResponse<15000,o=ctx.observation,c=ctx.status.camper,b=authorized&&fresh(o?.batteryAt)&&num(o?.battery)&&o.battery>=0&&o.battery<=100?o.battery:null;
if(!authorized)stop('監控停止：本機服務或授權無法確認');
if(authorized&&autoArmPending){autoArmPending=false;armed=true;previous.clear();event('自動啟動快照監控');}
// Display the last valid vehicle SOC, even if stale; keep b (fresh SOC) for camping and protection.
const batteryTime=Date.parse(o?.batteryAt),reported=authorized&&num(o?.battery)&&o.battery>=0&&o.battery<=100&&Number.isFinite(batteryTime)&&batteryTime<=Date.now()?o.battery:null;
put('v3Soc',reported===null?'—':reported.toFixed(1).replace(/\.0$/,'')+'%');renderSocGauge(reported,reported!==null&&fresh(o.batteryAt));
put('v3SocStamp',reported===null?'尚無有效車端電量回報':'車端 '+new Date(batteryTime).toLocaleString('zh-TW',{timeZone:'Asia/Taipei',hour12:false})+' · '+(fresh(o.batteryAt)?'30 分鐘內回報':'較舊資料（最後一次回報）'));const display=id=>authorized?field(id)?.display??'—':'—';renderCharging(authorized);
renderCamp();
const access=authorized?ctx.access:buildVehicleAccessState([]);let issues=0,unknown=0;
for(const value of Object.values(access)){if(value.tone==='open'||value.tone==='warn')issues++;else if(value.tone==='unknown')unknown++;}
if(armed)for(const change of compareVehicleAccess(access,previous))event(change.message+' · 車端 '+date(change.stamp));
put('v3GuardState',!armed?'待機':issues?'異常回報 '+issues+' 項':unknown?'監控中 · '+unknown+' 項待確認':'監控中 · 已回報項目正常');put('v3GuardStamp',authorized?'快照保存 '+date(ctx.snapshot?.savedAt)+' · 各部位時間見下方':'授權或服務未確認');$('v3Arm').disabled=!authorized||armed;$('v3Disarm').disabled=!armed;const shortcut=$('vcGuardArm');shortcut.disabled=false;put('vcGuardArmLabel','哨兵監視詳細');shortcut.title='查看哨兵監視詳細';const badge=$('v764GuardBadge');badge.dataset.active=String(armed);put('v764GuardLabel',armed?'哨兵啟動':'哨兵關閉');const quick=$('vcQuickGuard');quick.disabled=false;put('vcQuickGuardLabel','哨兵監視詳細');quick.setAttribute('aria-label','哨兵監視詳細');quick.removeAttribute('aria-pressed');quick.title=shortcut.title;
}
let campSampleTime=performance.now();
function renderCamp(){if(!ctx)return;
const authorized=ctx.authorized&&Date.now()-lastResponse<15000,o=ctx.observation,c=ctx.status.camper,b=authorized&&fresh(o?.batteryAt)&&num(o?.battery)&&o.battery>=0&&o.battery<=100?o.battery:null;
const batteryTime=Date.parse(o?.batteryAt),reported=authorized&&num(o?.battery)&&o.battery>=0&&o.battery<=100&&Number.isFinite(batteryTime)&&batteryTime<=Date.now()?o.battery:null;
const display=id=>authorized?field(id)?.display??'—':'—';
// V5.1: display the same validated SOC as Energy Center; stale values are display/standby estimates only.
const remaining=authorized&&c?.active&&num(c.remainingSeconds)?Math.max(0,c.remainingSeconds-(performance.now()-campSampleTime)/1000):null;
const cap=$('scCapacity').valueAsNumber,load=$('scLoad').valueAsNumber,threshold=c?.active?c.minBatteryPercent:$('protect').checked?$('threshold').valueAsNumber:null;
const capValid=num(cap)&&cap>=1&&cap<=200,loadValid=num(load)&&load>=.1&&load<=20,thresholdValid=num(threshold)&&threshold>=0&&threshold<=100;
const active=Boolean(c?.active),hours=$('hours').valueAsNumber,planned=num(hours)&&hours>=1/60-1e-9&&hours<=24?Math.floor(hours*3600):null;
const limit=active?remaining:planned,estimateBattery=active?b:reported;
const rawEnergySeconds=estimateBattery!==null&&capValid&&loadValid&&thresholdValid?Math.floor(Math.max(0,estimateBattery-threshold)*cap/100/load*3600):null;
// Project the energy budget from the newer of session start and battery observation.
// The same sample cannot reset the countdown on each 2-second status poll.
const sessionAge=active&&remaining!==null&&num(c?.totalMinutes)?Math.max(0,c.totalMinutes*60-remaining):0;
const sampleAge=active&&b!==null?Math.max(0,(Date.now()-Date.parse(o.batteryAt))/1000):0;
const energySeconds=rawEnergySeconds===null?null:Math.max(0,rawEnergySeconds-(active?Math.min(sessionAge,sampleAge):0));
const estimate=authorized&&limit!==null&&(energySeconds!==null||threshold===null||active)?Math.min(limit,energySeconds??limit):null;
const clock=n=>{n=Math.ceil(n);return [Math.floor(n/3600),Math.floor(n%3600/60),Math.floor(n%60)].map(v=>String(v).padStart(2,'0')).join(':');};
put('v3CampTime',estimate===null?'—':clock(estimate));
put('camp51EstimateNote',!authorized?'授權或服務待確認':estimate===null?'缺少有效設定或電量，暫無估算':active?(energySeconds===null?'剩餘總時限；電量限制待確認':'執行中 · 取總時限與電量門檻較短者'):('待機規劃 · '+(energySeconds===null?'設定總時限（未啟用電量門檻）':b===null?'依較舊電量估算，啟動前須確認':'取設定時長與電量門檻較短者')));
// V7.8.4: homepage is a status-only navigation card. Detailed estimates stay below.
const campShortcut=$('vcCampCard'),campPhase=c?.phase;
const campPhases={preflight:'露營準備中',camper_initial_wake_recheck:'重新讀取車況',camper_initial_wake:'喚醒車輛中',camper_initial_start:'空調啟動中',wait_start:'等待啟動確認',wait_refresh:'等待車況確認',running:'露營模式運作中',waiting_expiry:'等待本輪到期',renewing:'空調接續中',camper_manual_read:'讀取車況中',camper_manual_restart:'空調接續中',camper_round_update:'更新空調時間',camper_renew_stop:'空調接續中',camper_renew_start:'空調接續中',stopping:'停止中',wait_final_stop:'等待關閉確認',error:'操作異常',unconfirmed:'結果待確認'};
const estimateExpired=authorized&&active&&estimate===0;
const normalPhase=campPhase==='running'||campPhase==='waiting_expiry';
const campState=!authorized?'unknown':campPhase==='error'?'error':active?(normalPhase&&!estimateExpired?'active':'pending'):campPhase==='unconfirmed'?'unknown':'idle';
let campStatus=campState==='unknown'?'狀態待確認':campState==='error'?'操作異常':campState==='idle'?'待機':estimateExpired&&normalPhase?'估算到期・待確認':(campPhases[campPhase]||'露營狀態待確認');
// Refresh/start can be the initial operation or part of a subsequent renewal.
if(authorized&&active&&num(c?.cycles)&&c.cycles>0&&['wait_refresh','wait_start'].includes(campPhase))campStatus='空調接續中';
if(campShortcut.dataset.state!==campState)campShortcut.dataset.state=campState;
if($('scCamp').textContent!==campStatus)put('scCamp',campStatus);
const shortcutAria='開啟智慧露營 3.0 · '+campStatus;
if(campShortcut.getAttribute('aria-label')!==shortcutAria){campShortcut.setAttribute('aria-label',shortcutAria);campShortcut.title=shortcutAria;}
const total=c?.totalMinutes*60;$('v3CampProgress').hidden=remaining===null||!num(total)||total<=0;$('v3CampProgress').value=remaining!==null&&total>0?Math.min(100,remaining/total*100):0;
const end=estimate===null?null:new Date(Date.now()+estimate*1000);put('v3CampEnd',end?end.toLocaleTimeString('zh-TW',{timeZone:'Asia/Taipei',hour12:false,hour:'2-digit',minute:'2-digit'}):'—');put('camp51EndMeta',end?end.toLocaleDateString('zh-TW',{timeZone:'Asia/Taipei'})+' · '+(active?'執行中估算':'若現在啟動'):'尚無有效估算');
put('v3CampSoc',reported===null?'—':reported.toFixed(1).replace(/\.0$/,'')+'%');put('camp51SocMeta',$('v3SocStamp').textContent);$('camp51SocBar').hidden=reported===null;$('camp51SocBar').value=reported??0;
$('camp51ThresholdBar').hidden=!thresholdValid;$('camp51ThresholdBar').value=thresholdValid?threshold:0;
const temp=energyReport('climate_target',authorized);put('camp3Temp',temp.value);put('camp51TempMeta',temp.meta);
put('v3CampClimate','空調 '+(authorized&&fresh(o?.capturedAt)?o.state==='on'?'運作中':o.state==='off'?'已關閉':'未知':'待確認')+' · 設定 '+temp.value);
put('v3CampCapacity',capValid?'電池容量 '+cap+' kWh（能源中心設定）':'請先於電池能源中心設定可用容量');put('v3CampEstimate',energySeconds!==null?'距電量門檻約 '+(energySeconds/3600).toFixed(1)+' 小時（固定功率假設'+(b===null?'；較舊電量':'')+'）':'可用時間：無足夠資料或未啟用電量保護');
const projectedStart=active&&rawEnergySeconds!==null&&estimateBattery!==null?Math.max(0,estimateBattery-Math.min(sessionAge,sampleAge)/3600*load/cap*100):estimateBattery;
campingDetails(c,authorized,projectedStart,estimate,cap,load,threshold,display);

}
// Pure local display tick; no added vehicle/service requests.
setInterval(renderCamp,1000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)renderCamp();});
const original=window.renderSmartCenter;window.renderSmartCenter=c=>{const next=c.authorized?c.status.mode:null;if(next!==scope){stop('監控停止：模式變更');$('v3GuardLog').replaceChildren();$('camp3Log').replaceChildren();campPrevious=null;scope=next;}if(ctx!==c){lastResponse=Date.now();campSampleTime=performance.now();}ctx=c;original?.(c);render();};
// V5.3: shared capacity, with one canonical energy-center input.
const campCap=$('camp53Capacity'),energyCap=$('scCapacity');
campCap.value=energyCap.value;
campCap.addEventListener('input',()=>{energyCap.value=campCap.value;energyCap.dispatchEvent(new Event('input',{bubbles:true}));});
energyCap.addEventListener('input',()=>{campCap.value=energyCap.value;});
let historyKey=null,historySeq=0,historyBusy=false;
const campDate=v=>Number.isFinite(Date.parse(v))?new Date(v).toLocaleString('zh-TW',{timeZone:'Asia/Taipei',hour12:false}):'—';
const campNum=(v,d=2)=>num(v)?v.toFixed(d):'—';
const campStates={pending:'啟動待確認',running:'執行中',completed:'已確認關閉',unconfirmed:'停止未確認',not_started:'未確認啟動',interrupted:'服務中斷'};
const campReasons={duration:'達總時長',manual:'手動停止',battery:'達停止電量',battery_unknown:'電量未知',battery_stale:'電量過期',vehicle_stopped:'車端停止',shutdown:'服務停止',operation_failed:'操作失敗',stop_unconfirmed:'關閉未確認'};
function paintCampHistory(rows){
 const body=$('camp53Rows');body.replaceChildren();let sum=0,count=0;
 for(const r of rows){const tr=document.createElement('tr');const valid=num(r.netEnergyKwh)&&r.netEnergyKwh>=0;if(valid){sum+=r.netEnergyKwh;count++;}
 const timeText=num(r.observedHours)?Math.round(r.observedHours*60)+' 分':'—';
 const values=[campDate(r.requestedAt)+' / '+campDate(r.startedAt)+(r.adopted?'（接手既有空調）':''),campDate(r.endedAt)+' / '+(campStates[r.state]||'待確認'),timeText,(num(r.startSoc)?campNum(r.startSoc,1)+'%':'—')+' → '+(num(r.endSoc)?campNum(r.endSoc,1)+'%':'—'),num(r.netEnergyKwh)?(r.netEnergyKwh<0?'淨增加 '+campNum(-r.netEnergyKwh):campNum(r.netEnergyKwh)):'—',campNum(r.modelEnergyKwh),campNum(r.capacityKwh,1)+' kWh / '+campNum(r.powerKw,1)+' kW',String(r.cycles??0)+' / '+(campReasons[r.reason]||(r.reason?'其他停止原因':'—'))];
 values.forEach((v,i)=>{const td=document.createElement('td');td.textContent=v;if(i===3)td.title='電量回報：'+campDate(r.startSocAt)+' → '+campDate(r.endSocAt);tr.append(td);});body.append(tr);}
 put('camp53Count',String(rows.length));put('camp53Completed',String(rows.filter(r=>r.state==='completed').length));put('camp53NetTotal',count?campNum(sum)+' kWh':'—');
}
function camperHistoryKey(){const c=ctx?.status?.camper;return [ctx?.status?.mode,c?.sessionId,c?.phase,c?.active,c?.stopConfirmed,ctx?.status?.busy].join('|');}
function clearCampHistory(){historySeq++;historyKey=null;historyBusy=false;paintCampHistory([]);put('camp53HistoryStatus','尚未授權或服務待確認');}
async function loadCampHistory(){if(!ctx?.authorized||Date.now()-lastResponse>=15000){clearCampHistory();return;}const seq=++historySeq,key=camperHistoryKey();historyBusy=true;put('camp53HistoryStatus','讀取本機露營紀錄…');try{const r=await fetch('/api/camper/history',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const rows=await r.json();if(seq!==historySeq||!ctx?.authorized)return;if(!Array.isArray(rows))throw Error('invalid_history');paintCampHistory(rows);historyKey=key;put('camp53HistoryStatus',rows.length?'已載入 '+rows.length+' 筆本機紀錄':'尚無露營紀錄');}catch(e){if(seq===historySeq){historyKey=key;paintCampHistory([]);put('camp53HistoryStatus','無法載入露營紀錄，請重新載入。');}}finally{if(seq===historySeq)historyBusy=false;}}
function syncCampHistory(){if(!ctx?.authorized||Date.now()-lastResponse>=15000){if(historyKey!==null||historyBusy)clearCampHistory();return;}if(!$('camper').hidden&&!historyBusy&&historyKey!==camperHistoryKey())void loadCampHistory();}
$('camp53Reload').onclick=loadCampHistory;
new MutationObserver(syncCampHistory).observe($('camper'),{attributes:true,attributeFilter:['hidden']});
const previousSmartRender=window.renderSmartCenter;window.renderSmartCenter=c=>{const oldScope=ctx?.authorized?ctx.status.mode:null,newScope=c.authorized?c.status.mode:null;if(oldScope!==newScope)clearCampHistory();previousSmartRender(c);syncCampHistory();};
// V5.2: page navigation only; never send a camper command from these shortcuts.
const campSettings=$('camp52Settings'),campSettingsSummary=$('camp52SettingsSummary'),campGoSettings=$('camp52GoSettings');
function syncCampSettings(){campGoSettings.setAttribute('aria-expanded',String(campSettings.open||$('v751CampModal').open));}
campSettings.addEventListener('toggle',syncCampSettings);$('v751CampModal').addEventListener('close',syncCampSettings);syncCampSettings();
$('camp52GoStandby').addEventListener('click',()=>{campSettings.open=false;syncCampSettings();const target=$('camp52Standby');target.focus({preventScroll:true});target.scrollIntoView({block:'start'});});
const night=$('camp3Night');function syncNight(){const on=document.documentElement.classList.contains('sc-night');night.setAttribute('aria-pressed',String(on));night.title=on?'恢復亮度':'夜間低亮度';night.setAttribute('aria-label',night.title);night.innerHTML=on?'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2"/></svg>':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M20.9 13.4A9 9 0 0 1 10.6 3.1 9 9 0 1 0 20.9 13.4Z"/></svg>';}night.onclick=()=>{$('scNight').click();syncNight();};$('scNight').addEventListener('click',syncNight);syncNight();
function armGuard(){if(!ctx?.authorized||Date.now()-lastResponse>=15000||armed)return;armed=true;previous.clear();event('啟動快照監控');render();}
$('v3Arm').onclick=armGuard;$('v3Disarm').onclick=()=>{autoArmPending=false;stop('手動停止監控');render();};$('v3Clear').onclick=()=>$('v3GuardLog').replaceChildren();document.addEventListener('input',e=>{if(e.target.closest('#camper,#batterycenter,#v764CampSettingsDialog'))render();});setInterval(()=>{if(Date.now()-lastResponse>=15000&&ctx){render();syncCampHistory();}},5000);
})();
