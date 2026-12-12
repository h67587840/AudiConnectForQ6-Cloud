'use strict';
// Aggregate persisted charge observations, not physical plug-in sessions. No Audi requests.
function buildChargeRecords(input){
 const rows=input.filter(r=>r&&Number.isFinite(Date.parse(r.at))).slice().sort((a,b)=>Date.parse(a.at)-Date.parse(b.at));
 const unique=[];for(const r of rows){const prev=unique.at(-1);if(prev&&Date.parse(prev.at)===Date.parse(r.at)){if(['state','soc','type','powerKw','conflict'].some(k=>prev[k]!==r[k]))unique[unique.length-1]={...prev,conflict:true};}else unique.push(r);}
 const result=[];let active=null,previous=null;const mins=(a,b)=>(Date.parse(b.at)-Date.parse(a.at))/60000;
 const soc=r=>typeof r.soc==='number'&&Number.isFinite(r.soc)&&r.soc>=0&&r.soc<=100?r.soc:null;
 function finish(state){if(active){active.status=state;result.push(active);active=null;}}
 for(const r of unique){
  if(active&&mins(previous,r)>45)finish('回報中斷');
  if(r.conflict||!['charging','inactive'].includes(r.state)){finish('回報不完整');previous=r;continue;}
  if(r.state==='inactive'){finish('已觀測停止');previous=r;continue;}
  if(active&&active.type&&r.type&&active.type!==r.type)finish('類型變更／待確認');
  if(!active)active={start:r.at,end:r.at,startSoc:soc(r),endSoc:soc(r),type:r.type||null,count:1,minutes:0};
  else{active.end=r.at;active.endSoc=soc(r);active.type=active.type||r.type||null;active.count++;active.minutes=(Date.parse(active.end)-Date.parse(active.start))/60000;}
  previous=r;
 }
 finish('尚未觀測停止');return result;
}
if(typeof module!=='undefined')module.exports={buildChargeRecords};
if(typeof document!=='undefined')(()=>{
const el=id=>document.getElementById(id), panel=el('smart');if(!panel)return;
const put=(id,v)=>{el(id).textContent=v;}, num=v=>typeof v==='number'&&Number.isFinite(v), fresh=t=>Number.isFinite(Date.parse(t))&&Date.parse(t)<=Date.now()&&Date.now()-Date.parse(t)<=1800000, fmt=(v,d=1)=>num(v)?v.toFixed(d):'—', time=t=>Number.isFinite(Date.parse(t))?new Date(t).toLocaleString('zh-TW',{timeZone:'Asia/Taipei',hour12:false}):'—';
let current=null,fence=null,notified=new Set(),history=[],loadSeq=0,scope=null,loadedKey=null,inFlight=false,truncated=false;
const field=(id)=>{const rows=(current?.snapshot?.fields||[]).filter(f=>f.id===id).sort((a,b)=>(Date.parse(b.capturedAt)||0)-(Date.parse(a.capturedAt)||0));const f=rows[0];return f&&f.quality==='ok'&&fresh(f.capturedAt)&&rows.filter(x=>x.capturedAt===f.capturedAt).every(x=>x.quality==='ok'&&x.display===f.display)?f:null;};
// Maintenance counters change slowly. Display the last reported value with its own timestamp;
// do not relax the freshness checks used for notifications or vehicle control.
function serviceReport(id,unit){
 const rows=(current?.authorized?current.snapshot?.fields||[]:[]).filter(f=>f.id===id);
 const stamp=f=>{const t=Date.parse(f.capturedAt);return Number.isFinite(t)?t:-Infinity;};
 const latest=rows.reduce((best,f)=>!best||stamp(f)>=stamp(best)?f:best,null);
 if(!latest)return {value:'—',meta:'尚無車端回報'};
 const t=stamp(latest),same=rows.filter(f=>stamp(f)===t);
 if(t>Date.now())return {value:'—',meta:'車端時間異常'};
 if(latest.quality!=='ok'||!num(latest.number)||same.some(f=>f.quality!=='ok'||f.number!==latest.number))return {value:'—',meta:'未提供有效數值或回報不一致'};
 const meta=t===-Infinity?'車端時間未知':(fresh(latest.capturedAt)?'車端回報':'較舊資料')+' · '+time(latest.capturedAt);
 return {value:fmt(latest.number,0)+' '+unit,meta,number:latest.number,stale:!fresh(latest.capturedAt)};
}
function renderService(){
 const mileage=serviceReport('mileage','km'),km=serviceReport('inspection_km','km'),days=serviceReport('inspection_days','天');
 // Both mileage endpoints use the SAME absolute scale; never add remaining km to the odometer.
 const n=mileage.number>=0?mileage.number:null,k=km.number??null,d=days.number??null;
 const max=Math.max(15000,Math.ceil(Math.max(n??0,k??0)/5000)*5000);
 for(const [report,target] of [[mileage,'vcMileage'],[km,'scServiceKm'],[days,'scServiceDays']]){put(target,report.value);if(typeof window.cockpitCompactMeta==='function')window.cockpitCompactMeta(target+'Meta',report.meta);else put(target+'Meta',report.meta);}
 window.renderSharedSportGauge?.('v716Mileage','v716Km',n,k,0,max,mileage.stale,km.stale);
 put('v716MileageScale',n==null&&k==null?'—':max.toLocaleString('zh-TW')+' km');
 window.renderSportGauge?.('v716Days',d,0,Math.max(730,Math.ceil((d??0)/365)*365),'天',days.stale);
 if(k!=null&&k<0)put('scServiceKm','已逾 '+fmt(Math.abs(k),0)+' km');
 if(d!=null&&d<0)put('scServiceDays','已逾 '+fmt(Math.abs(d),0)+' 天');
}
const battery=()=>{const o=current?.observation;return current?.authorized&&num(o?.battery)&&o.battery>=0&&o.battery<=100&&fresh(o.batteryAt)?o.battery:null;};
const val=(id,min,max)=>{const e=el(id),v=e.valueAsNumber;return num(v)&&v>=min&&v<=max?v:null;};
function calculate(){const ids=[['scCapacity',1,200],['scStart',0,100],['scTarget',0,100],['scEff',1,100],['scHome',0,1000],['scAc',0,1000],['scDc',0,1000]],vs=ids.map(x=>val(...x));const [cap,start,target,eff,home,ac,dc]=vs;
 const install=val('scInstall',0,1e7),monthly=val('scMonthly',0,1e5),load=val('scLoad',.1,20);
 const resultIds=['scCostStored','scCostGrid','scCostHome','scCostAc','scCostDc','scCostPayback'];
 const valid=!vs.some(v=>v===null)&&target>=start;
 el('scCostMessage').hidden=valid;put('scCostMessage',valid?'':'請輸入有效數字，且目標 SOC 不得低於起始 SOC。');
 let values=resultIds.map(()=> '—');
 if(valid){const stored=cap*(target-start)/100,kwh=stored/(eff/100),saving=monthly===null?null:(ac-home)*monthly;values=[fmt(stored,2)+' kWh',fmt(kwh,2)+' kWh','NT$ '+fmt(kwh*home,0),'NT$ '+fmt(kwh*ac,0),'NT$ '+fmt(kwh*dc,0),install===null||saving===null?'請確認安裝成本及每月電量':saving>0?fmt(install/saving/12,1)+' 年':'無正向節省'];}
 resultIds.forEach((id,i)=>{if(el(id).textContent!==values[i])put(id,values[i]);});
}

function alertOnce(key,message,active){if(!active){notified.delete(key);return;}if(notified.has(key))return;notified.add(key);const li=document.createElement('li');li.textContent=`${time(new Date().toISOString())}｜${message}`;el('scAlerts').prepend(li);while(el('scAlerts').children.length>50)el('scAlerts').lastChild.remove();if('Notification'in window&&Notification.permission==='granted'){try{new Notification('Audi Connect 車況提醒',{body:message});}catch{}}}
function position(){const lat=field('position_lat'),lon=field('position_lon');return lat&&lon&&lat.capturedAt===lon.capturedAt&&num(lat.number)&&num(lon.number)&&Math.abs(lat.number)<=90&&Math.abs(lon.number)<=180?{lat:lat.number,lon:lon.number}:null;}
function distance(a,b){const rad=Math.PI/180,dlat=(b.lat-a.lat)*rad,dlon=(b.lon-a.lon)*rad,h=Math.sin(dlat/2)**2+Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin(dlon/2)**2;return 6371000*2*Math.asin(Math.sqrt(Math.min(1,Math.max(0,h))));}
window.renderSmartCenter=ctx=>{const nextScope=ctx.authorized?ctx.status.mode:null;if(scope!==nextScope){scope=nextScope;fence=null;notified.clear();history=[];loadSeq++;loadedKey=null;inFlight=false;truncated=false;el('scAlerts').replaceChildren();renderChargeLog();put('scFenceStatus','未設定圍籬');put('scHistoryStatus',ctx.authorized?'尚未載入':'尚未授權');}current=ctx;syncChargeLog();const b=battery();put('scStatus',ctx.authorized?'':'尚未授權');
 const access=ctx.authorized?(ctx.access??buildVehicleAccessState([])):buildVehicleAccessState([]),lock=access.lock,parts=Object.entries(access).filter(([key])=>key!=='lock').map(([,v])=>v),openings=parts.filter(v=>v.fresh&&v.tone==='open'),unknown=parts.filter(v=>!v.fresh||v.tone==='unknown'),unlocked=lock.tone==='warn';put('scGuardDetail',`未關閉回報 ${openings.length} 項${unknown.length?' · '+unknown.length+' 項待確認':''}`);el('scGuardDetail').dataset.state=openings.length?'warn':unknown.length?'unknown':'ok';
 const days=ctx.authorized?field('inspection_days')?.number:null,km=ctx.authorized?field('inspection_km')?.number:null;renderService();const low=val('scLow',0,100);put('scAnalysis',b===null?'缺少新鮮電量，暫不判斷。':low!==null&&b<=low?'電量達提醒門檻，請確認充電安排。':'電量未達低電量提醒門檻；不代表電池健康正常。');
 if(ctx.authorized){alertOnce('low','電量達低電量提醒門檻',b!==null&&low!==null&&b<=low);alertOnce('lock','車端回報門鎖未上鎖',unlocked);alertOnce('opening','車端回報門窗未關閉',openings.length>0);alertOnce('service','保養期限接近',num(days)&&days<=30||num(km)&&km<=500);const p=position(),r=val('scRadius',50,10000);if(fence&&p&&r!==null){const d=distance(fence,p);put('scFenceStatus',`距設定中心約 ${fmt(d,0)} m；半徑 ${r} m`);alertOnce('fence','停車回報超出設定圍籬',d>r);}}
 calculate();};
const dateLocal=d=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).format(d);
el('scLogTo').value=dateLocal(new Date());el('scLogFrom').value=dateLocal(new Date(Date.now()-29*86400000));
function renderChargeLog(){const cap=val('scCapacity',1,200),eff=val('scEff',1,100),rate=val(el('scLogRate').value,0,1000);let sum=0,estimated=0;
 const rows=history.map(r=>{const energy=cap!==null&&eff!==null&&r.count>1&&num(r.startSoc)&&num(r.endSoc)&&r.endSoc>=r.startSoc?cap*(r.endSoc-r.startSoc)/eff:null;if(energy!==null){sum+=energy;estimated++;}const tr=document.createElement('tr');for(const v of [time(r.start),time(r.end),r.count>1?fmt(r.minutes,0)+' 分':'單筆',r.type||'未知',`${num(r.startSoc)?fmt(r.startSoc)+'%':'—'} → ${num(r.endSoc)?fmt(r.endSoc)+'%':'—'}`,energy===null?'—':fmt(energy,2),energy===null||rate===null?'—':fmt(energy*rate,0),r.status]){const td=document.createElement('td');td.textContent=v;tr.append(td);}return tr;});
 el('scTimeline').replaceChildren(...rows.reverse().slice(0,1000));put('scLogCount',String(history.length));put('scLogComplete',String(history.filter(r=>r.status==='已觀測停止').length));put('scLogEnergy',estimated?fmt(sum,2)+' kWh':'—');}
const logKey=()=>[current?.status?.mode,current?.snapshot?.savedAt,el('scLogFrom').value,el('scLogTo').value].join('|');
async function load(){const seq=++loadSeq;const key=logKey();inFlight=true;try{if(!current?.authorized)throw Error('尚未授權');const from=el('scLogFrom').value,to=el('scLogTo').value,span=(Date.parse(to)-Date.parse(from))/86400000;if(!from||!to||!num(span)||span<0||span>365)throw Error('日期範圍須為 366 天內');put('scHistoryStatus','讀取本機充電紀錄…');const response=await fetch('/api/charges?from='+encodeURIComponent(from)+'&to='+encodeURIComponent(to),{cache:'no-store'});if(!response.ok)throw Error('HTTP '+response.status);const data=await response.json();if(seq!==loadSeq||!current?.authorized)return;history=buildChargeRecords(Array.isArray(data.records)?data.records:[]);truncated=!!data.truncated;renderChargeLog();put('scHistoryStatus',`${history.length} 筆觀測區段 · ${Array.isArray(data.records)?data.records.length:0} 筆 SQLite 樣本${truncated?' · 達查詢上限，請縮短日期':''}；查詢邊界可能截斷充電，最多顯示最近 1,000 筆。`);}catch(e){if(seq===loadSeq){history=[];renderChargeLog();put('scHistoryStatus','無法載入：'+e.message);}}finally{if(seq===loadSeq){loadedKey=key;inFlight=false;}}}
function syncChargeLog(){if(current?.authorized&&!el('batterycenter').hidden&&!inFlight&&loadedKey!==logKey())void load();}
new MutationObserver(syncChargeLog).observe(el('batterycenter'),{attributes:true,attributeFilter:['hidden']});
document.addEventListener('input',e=>{if(!e.target.closest('#smart,#guard,#batterycenter,#camper,#v764CampSettingsDialog'))return;if(current)window.renderSmartCenter(current);else calculate();if(['scCapacity','scEff','scHome','scAc','scDc','scLogRate'].includes(e.target.id))renderChargeLog();});el('scLogRate').addEventListener('change',renderChargeLog);el('scUseSoc').onclick=()=>{const b=battery();if(b!==null)el('scStart').value=b;calculate();};el('scHistory').onclick=load;el('scFence').onclick=()=>{const p=current?.authorized?position():null;if(!p){put('scFenceStatus','無新鮮且一致的停車位置，未設定。');return;}fence=p;notified.delete('fence');window.renderSmartCenter(current);};el('scClearFence').onclick=()=>{fence=null;notified.delete('fence');put('scFenceStatus','未設定圍籬');};el('scNotify').onclick=async()=>{if(!('Notification'in window)){put('scStatus','瀏覽器不支援通知');return;}const p=await Notification.requestPermission();el('scNotify').textContent=p==='granted'?'通知已允許':'通知未允許';};el('scFull').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}catch{put('scStatus','此瀏覽器不支援全螢幕');}};el('scNight').onclick=()=>{const on=document.documentElement.classList.toggle('sc-night');el('scNight').setAttribute('aria-pressed',String(on));put('scNightLabel',on?'恢復亮度':'夜間低亮度');};let installEvent;window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installEvent=e;el('scInstallApp').hidden=false;});el('scInstallApp').onclick=async()=>{if(installEvent){await installEvent.prompt();installEvent=null;el('scInstallApp').hidden=true;}};if('serviceWorker'in navigator)navigator.serviceWorker.register('/smart-sw.js').catch(()=>{});calculate();
})();
