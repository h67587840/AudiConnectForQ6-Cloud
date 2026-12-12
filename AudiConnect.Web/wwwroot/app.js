'use strict';
let quickInitiated=false,manualClimatePending=false,climateDialogPending=false;
let climateProgress=null,climateProgressTimer=null;
let v751CampTrack=null,v751CampChecking=false,v751CampCloseTimer=null;
const $=id=>document.getElementById(id);let csrf='',status=null,snapshot=null,operation=null,waiting=false,loading=false,lastSession=null;
const text=(id,value)=>{$(id).textContent=value??'—';};
const date=v=>v?new Date(v).toLocaleString('zh-TW',{hour12:false,timeZone:'Asia/Taipei'}):'未知';
const age=v=>{if(!v)return '時間未知';const n=(Date.now()-new Date(v).getTime())/1000;return !Number.isFinite(n)?'時間未知':n<0?'時間異常':n>1800?'較舊':'車端回報';};
const messages={lock_timeout:"門鎖操作已達期限，尚未送出門鎖指令；請確認電門及車況。",lock_wake_timeout:"30 秒內未取得可用車況，未送出門鎖指令；請確認電門及車況。",temperature_timeout:"空調設定已達 30 秒期限，尚未完成；請先讀取車況。",restart_timer_not_extended:"Audi 雲端成功，但新車端回報未確認計時延長。",restart_requires_active:"須有有效的遠端空調 ON 與剩餘時間回報",horn_unconfirmed:"鳴笛指令結果未確認，請勿重送。",flash_cooldown:"近期已送出閃燈或鳴笛，請稍後再試",invalid_charge_target:"充電目標須為 20–100% 的整數",park_confirmation_required:"請確認車輛已停妥",charge_target_not_reported:"車端未提供充電目標設定",parking_position_missing:"車端沒有有效停車座標",charge_target_unconfirmed:"尚未取得新的車端充電目標回報，請勿重送",flash_unconfirmed:"閃燈請求結果尚未確認，請勿重送",invalid_climate_settings:"空調設定參數無效",climate_setting_not_reported:"車輛未回報所選設定，未送出寫入",climate_wake_unconfirmed:'30 秒內未取得可用的空調回報或原廠喚醒成功結果，未送出空調指令；請查看 myAudi 或 API 診斷',wake_rejected:'Audi 拒絕喚醒請求，未送出後續控制指令；請查看 API 診斷',wake_cooldown_status_unavailable:"近期已喚醒車輛，已重新查詢車況但仍無有效回報；未送出控制指令。請確認車況或使用 myAudi。",wake_cooldown:'近期已送出喚醒請求，為避免重複喚醒，請稍後讀取車況再試（自動喚醒間隔 3 分鐘）',wake_unconfirmed:'已嘗試喚醒，但 120 秒內未取得相關車端的新回報；未送出控制指令，請查看 myAudi 或 API 診斷', lock_pin_not_configured:"請先設定 S-PIN（模擬模式使用測試碼）",lock_capability_missing:"Audi 未回報門鎖能力，未送出指令",lock_state_stale:"門鎖狀態過期或無法辨識，請讀取車況",pin_invalid:"請輸入四位數字",pin_windows_required:"僅 Windows 支援本機加密保存",pin_confirmation_required:"請確認儲存或移除設定",lock_live_unverified:"實車門鎖授權流程尚未確認，請使用 myAudi",lock_confirmation_required:"請確認車輛停妥及熄火",lock_demo_pin_invalid:"模擬驗證碼錯誤",lock_unconfirmed:"Audi 車端未於期限內確認門鎖結果；請確認電門及車門狀態，勿重複送出指令。",invalid_temperature:"溫度須為 16～30°C，以 0.5°C 為單位",temperature_settings_missing:"Audi 未回報可用的空調設定，未送出寫入",temperature_settings_invalid:"既有空調設定無法判讀，未送出寫入",temperature_settings_unknown:"存在未辨識的空調設定欄位，為避免覆蓋其他設定已停止",temperature_body_mode_invalid:"溫度寫入格式設定無效",temperature_fixed_override:"請先移除 appsettings.json 的固定 TargetTemperatureC 設定",temperature_unconfirmed:"溫度尚未獲車端確認，請讀取車況或查看 myAudi，勿直接重送",audi_command_failed:'Audi 原廠回報遠端指令執行失敗，請查看 API 診斷及車輛條件',climate_already_on:'目前空調已啟用，未重複送出開啟指令',climate_preflight_stale:'車端空調回報時間過舊或無效，未送出空調指令；請讀取車況或查看 myAudi',climate_unknown:'空調狀態仍未知，請讀取車況或查看 myAudi',status_unavailable:'無法取得車況，請稍後讀取或喚醒車輛',vehicle_running:'車輛運作中，請熄火後再開啟遠端空調',drive_unknown:'無法確認車輛已熄火；請更新車況並確認 DriveStatus 欄位設定',drive_stale:'車輛啟動狀態已過期，請更新車況',invalid_drive_state:'無效的模擬車輛狀態',request_rejected:'Audi API 拒絕指令，請檢查車輛條件及控制權限',service_unavailable:'Audi 服務暫時不可用或請求過多',invalid_vehicle_id:'請輸入正確的 17 碼 VIN',configured_vin_differs:'已設定車輛，若需更換請先重設',login_not_pending:'沒有等待中的 Audi 登入，請重新登入',login_required:'請先登入 Audi',live_controls_disabled:'實車控制尚未啟用',vehicle_busy:'有操作進行中',battery:'已達電量門檻',battery_unknown:'電量未知',battery_stale:'電量資料過舊',duration:'總時長到期',manual:'手動停止',shutdown:'服務停止',vehicle_stopped:'車端空調已停止',vehicle_confirmation_timeout:'120 秒內未確認車端結果（不代表原廠拒絕）；請先讀取車況或查看 myAudi，勿重複送出',reauthorize_required:'請重新授權',authorization_blocked:'授權遭拒，請重新登入',confirm_stop_before_retry:'上次結果不明，請先確認停止',no_active_camper:'無露營會話（不代表空調已關閉）',request_conflict:'請求 ID 衝突',invalid_settings:'請檢查時間及電量設定',stop_unconfirmed:'未確認空調關閉',callback_invalid:'回呼網址不符或已過期',network_error:'網路連線逾時或失敗',curl_openssl_unavailable:'Windows 10 找不到可用的 OpenSSL curl，請確認 C:/tools/curl/bin/curl.exe 或專案 tools/curl/bin/curl.exe 支援 OpenSSL 與 HTTP2，或設定 Audi:CurlPath',invalid_transport_request:'連線請求格式無效',operation_failed:'操作失敗',session_not_editable:'露營會話已不可修改'};
const msg=v=>{if(!v)return '—';const [code,...details]=String(v).split('|');return (messages[code]||code)+(details.length?'（'+details.join(' · ')+'）':'');};
async function api(path,body,timeoutMs,abortSignal){const opts=body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)};const signal=abortSignal??(timeoutMs&&globalThis.AbortSignal?.timeout?AbortSignal.timeout(timeoutMs):undefined);const res=await fetch(path,{...opts,cache:'no-store',...(signal?{signal}:{})});let data;try{data=await res.json();}catch{data={};}if(!res.ok){const e=new Error(data.error||'HTTP '+res.status);e.httpStatus=res.status;e.response=data;throw e;}return data;}
function showMessage(s){text('message',s);$('message').classList.toggle('v758-read-status-hidden',/^(車況讀取完成|正在送出讀取車況請求|正在讀取車況，可查看讀取進度)/.test(s));if(quickInitiated){text('quickFeedback',s);$('quickFeedback').hidden=!s||$('message').classList.contains('v758-read-status-hidden');clearTimeout(quickFeedbackTimer);quickFeedbackTimer=setTimeout(()=>{$('quickFeedback').hidden=true;},20000);}}
function getTemperatureField(){
 const saved=latestField(snapshot?.fields??[],'climate_target'),m=status?.temperatureCommand,actual=status?.confirmedTemperature??(['vehicle_confirmed','already_set'].includes(m?.result)?m.reported:null);
 if(!actual||actual.quality!=='ok')return saved;
 const t=Date.parse(actual.capturedAt),s=Date.parse(saved?.capturedAt);
 return Number.isFinite(t)&&(!Number.isFinite(s)||t>s)?actual:saved;
}
function getField(id){return id==='climate_target'?getTemperatureField():snapshot?.fields?.find(f=>f.id===id);}
const groups=[['access','門窗與門鎖'],['energy','充電與續航'],['timers','車內計時設定（唯讀）']];
const primary=new Set(['door_lock','battery','range','charging','charge_power','charge_remaining','target_soc','plug','climate','climate_target','climate_remaining','mileage','inspection_days','inspection_km']);
let mapsEmbedKey='';
let lastSnapshotKey='',authState={},firstStatus=true,previousAccountState=null;
let accessDemoConfigured=false,accessPinConfigured=false;
function v772TokenReady(){return status?.mode==='live'&&!!status.vehicleConfigured&&!!authState.hasTokens&&!authState.blocked;}
let v772PinAcceptedSession=false;
// Preserve an already-running camping session's STOP controls, even if local PIN storage is temporarily unavailable.
function accountReady(){return v772TokenReady()&&(accessPinConfigured||v772PinAcceptedSession||status.camper?.active===true);}
let v772LoginBusy=false,v772PinBusy=false,v772VinEdited=false;
let vinLoadState='idle',vinGeneration=0,v769ManualAccount=false,v769VinBusy=false;
function resetVinDisplay(){vinGeneration++;vinLoadState='idle';v772VinEdited=false;$('vin').value='';$('vinStatus').hidden=true;$('retryVin').hidden=true;}
function openAccount(){if(!$('account').open){$('account').showModal();syncVin();}}
function closeAccount(){v769ManualAccount=false;if($('account').open)$('account').close();resetVinDisplay();}
async function loadSavedVin(){
 if(vinLoadState==='loading'||!$('account').open||status?.mode!=='live'||!status.vehicleConfigured||waiting||status.busy)return;
 const generation=++vinGeneration;vinLoadState='loading';if(!v772VinEdited)$('vin').value='';$('vinStatus').hidden=false;text('vinStatus','正在讀取已儲存的 VIN…');$('retryVin').hidden=true;
 try{const result=await api('/api/vehicle/identity',{});
  if(generation!==vinGeneration||!$('account').open||!status?.vehicleConfigured||status.mode!=='live')return;
  if(typeof result.vin!=='string'||!/^[A-HJ-NPR-Z0-9]{17}$/.test(result.vin))throw new Error('invalid_saved_vin');
  if(!v772VinEdited)$('vin').value=result.vin;vinLoadState='loaded';$('vinStatus').hidden=true;text('vinStatus','');
 }catch(e){if(generation!==vinGeneration||!$('account').open)return;vinLoadState='error';text('vinStatus','無法讀取已儲存的 VIN，請重新讀取。');$('retryVin').hidden=false;}
}
function syncVin(){if(!status)return;const configured=!!status.vehicleConfigured,sim=status.mode==='simulation';
 const loginPhase=!accountReady()&&!sim; $('vinSetup').hidden=v772TokenReady()&&loginPhase;$('vin').readOnly=!loginPhase&&configured;$('vin').disabled=waiting||v772LoginBusy;$('saveVin').disabled=configured||waiting||status.busy||sim;
 text('saveVin',configured?'車輛已儲存':'儲存車輛');
 $('saveVin').hidden=loginPhase||configured;$('v769ChangeVin').hidden=loginPhase||!configured||sim;$('v769PinOpen').hidden=loginPhase;$('v769ChangeVin').disabled=waiting||status.busy||status.camper.active||status.recoveryRequired;
 $('v769PinOpen').disabled=!accountReady()||waiting||status.busy||status.camper.active;
 $('login').hidden=accountReady()||v772TokenReady();$('v769OfficialRetry').hidden=accountReady()||v772TokenReady();$('login').setAttribute('aria-disabled',String(waiting||status.busy||v772LoginBusy||sim));$('vinHint').hidden=loginPhase;
 $('vin').placeholder=configured?'讀取已儲存的 VIN':'請輸入 17 碼 VIN';
 text('vinHint',configured?'已綁定車輛。':'請輸入車身號碼。');
 if(sim||!$('account').open){if(vinLoadState!=='idle')resetVinDisplay();return;}
 if(!configured)return;
 if(vinLoadState==='idle'&&!waiting&&!status.busy)void loadSavedVin();
}
function accountView(){const sim=status.mode==='simulation',ready=accountReady(),pinRequired=v772TokenReady()&&!ready,key=sim?'sim':ready?'ready':pinRequired?'pin':authState.blocked?'blocked':status.vehicleConfigured?'login':'vin';
 document.body.classList.toggle('v769-login-required',!sim&&!ready);$('accountTitle').textContent=sim||ready?'帳號與授權':'登入 Audi';$('accountClose').hidden=!sim&&!ready;
 $('v769AccountSettings').hidden=!ready;$('v769AccountSettings').disabled=waiting||status.busy||status.camper.active;
 text('accountAction',sim?'模擬設定':ready?'登出':'帳號與授權');$('accountAction').disabled=waiting||(ready&&(status.busy||status.camper.active));
 if(sim&&previousAccountState!=='sim')closeAccount();
 if(pinRequired&&!$('v764Logout').open&&!v772LoginBusy){if($('account').open)closeAccount();if(!$('v772PinDialog').open){$('v772PinInput').value='';$('v772PinConsent').checked=false;text('v772PinMessage','');$('v772PinDialog').showModal();}v772PinControls();}
 if(!pinRequired&&$('v772PinDialog').open){$('v772PinDialog').close();$('v772PinInput').value='';}
 if(pinRequired){previousAccountState=key;return;}
 if(ready&&!$('v764Logout').open&&previousAccountState!=='ready'){window.audiSelectTheme?.('rssport');if(previousAccountState!==null)$('tab-vehicle').click();}
 if(ready&&!v769ManualAccount){closeAccount();text('accountMessage','');$('callback').value='';}
 else if(!sim&&!status.busy&&!waiting&&previousAccountState!==key&&!$('readProgress').open&&!$('v764Logout').open&&!$('v772PinDialog').open){openAccount();}
 syncVin();
 if(!waiting&&(!status.busy||ready||sim)&&(!$('readProgress').open||ready||sim))previousAccountState=key;
}

// V4.8: translate known charging enum values for display only. Unknown values stay unconfirmed.
function chargeDetailDisplay(f){
 const common={invalid:'無效狀態',unknown:'未知狀態',undefined:'未回報',unavailable:'無法取得',notavailable:'無法取得',notsupported:'不支援',unsupported:'不支援',notapplicable:'不適用',error:'異常',fault:'異常',none:'無',off:'關閉',on:'開啟',active:'啟用',inactive:'未啟用'};
 const maps={charge_led:{green:'綠色',red:'紅色',white:'白色',yellow:'黃色',blue:'藍色',off:'熄滅',flashing:'閃爍',blinking:'閃爍'},charge_scenario:{manual:'手動充電',immediate:'立即充電',timer:'定時充電',scheduled:'排程充電',profile:'充電設定檔',ac:'交流慢充',dc:'直流快充'},charge_settings_state:{profile:'充電設定檔',manual:'手動設定',default:'預設設定',timer:'定時設定',enabled:'已啟用',disabled:'未啟用'},target_reachable:{reachable:'可達成',notreachable:'無法達成',unreachable:'無法達成',true:'可達成',false:'無法達成',yes:'可達成',no:'無法達成'},available_charge_modes:{manual:'手動充電',immediate:'立即充電',timer:'定時充電',scheduled:'排程充電',profile:'設定檔充電',preferredchargingtime:'偏好時段充電',ac:'交流慢充',dc:'直流快充'}};
 if(!Object.hasOwn(maps,f.id))return f.display;
 if(f.quality==='missing')return '未回報';if(f.quality==='conflict')return '回報不一致';if(f.quality==='invalid')return '無效狀態';
 return String(f.display??'').split(/[、,;]/).map(v=>{const t=v.trim();const k=t.toLowerCase().replace(/[ _.-]/g,'');if(Object.hasOwn(maps[f.id],k))return maps[f.id][k];if(Object.hasOwn(common,k))return common[k];if(!t||t==='—')return '未回報';if(/^[\u3400-\u9fff\s／（）()·0-9]+$/.test(t))return t;return '未能辨識的狀態';}).join('、');
}
function fieldCard(f){const card=document.createElement('div');card.className='metric';const label=document.createElement('div');label.className='label';label.textContent=f.label;const val=document.createElement('strong');val.textContent=chargeDetailDisplay(f);const stamp=document.createElement('small');stamp.textContent='車端 '+date(f.capturedAt)+' · '+age(f.capturedAt)+(f.quality==='ok'?'':' · '+({inferred:'推測欄位',missing:'未提供',invalid:'無效',conflict:'回報不一致',unrecognized:'未知狀態'}[f.quality]||'資料異常'));card.append(label,val,stamp);return card;}
// Read-only vehicle access diagram. Only use exact field IDs and projected locations.
const accessParts={bonnet:'引擎蓋',trunk:'尾門',frontLeft:'左前',frontRight:'右前',rearLeft:'左後',rearRight:'右後',sunRoof:'天窗'};
function accessMatches(f,part,ids){
 const loc=accessParts[part];
 if(!ids.includes(f.id)||typeof f.label!=='string')return false;
 const suffix=f.id==='doors'?'門蓋狀態':'車窗狀態';
 return f.label===loc+' '+suffix || f.label===loc+suffix || (f.id==='doors'&&['frontLeft','frontRight','rearLeft','rearRight'].includes(part)&&f.label===loc+'門');
}
function accessState(fields,part,ids,now=Date.now()){
 const matches=fields.filter(f=>accessMatches(f,part,ids));
 return accessValue(matches,false,now);
}
function accessValue(matches,isLock=false,now=Date.now()){
 const unknown=(label='未回報',stamp=null)=>({label,tone:'unknown',stamp,stampText:accessTime(stamp,now).text,fresh:false,locked:null});
 if(!matches.length)return unknown();
 const time=f=>{const t=Date.parse(f.capturedAt);return Number.isFinite(t)?t:-Infinity;};
 const latest=Math.max(...matches.map(time));const rows=matches.filter(f=>time(f)===latest);const f=rows[0];
 if(rows.some(r=>r.quality==='conflict')||new Set(rows.map(r=>[r.quality,r.display].join(':'))).size>1)return unknown('回報不一致',f.capturedAt);
 if(f.quality!=='ok'&&f.quality!=='unrecognized')return unknown(({invalid:'無法判讀',missing:'未回報',inferred:'未確認'})[f.quality]||'未知',f.capturedAt);
 const states=new Set(String(f.display??'').split('、').map(s=>s.trim()));
 const opened=states.has('未關閉'),closed=states.has('已關閉'),locked=states.has('已上鎖'),unlocked=states.has('未上鎖');
 const incomplete=f.quality!=='ok'||[...states].some(s=>!['未關閉','已關閉','已上鎖','未上鎖'].includes(s));
 if((opened&&closed)||(locked&&unlocked))return unknown('回報不一致',f.capturedAt);
 let label='未知',tone='unknown';
 if(isLock){if(!incomplete&&locked){label='已上鎖';tone='ok';}else if(unlocked){label='未上鎖';tone='warn';}}
 else if(opened){label=incomplete?'未關閉（部分未知）':'未關閉';tone='open';}
 else if(closed&&!incomplete){label=unlocked?'已關閉・未上鎖':'已關閉';tone=unlocked?'warn':'ok';}
 else if(unlocked){label='未上鎖・開閉未知';tone='warn';}
 else if(locked){label='已上鎖・開閉未知';}
 // Never treat stale/undated/future data as a confirmed safe state.
 const validity=accessTime(f.capturedAt,now);
 if(!validity.fresh){if(tone!=='unknown')label='上次'+label+'（待確認）';tone='unknown';}
 return {label,tone,stamp:f.capturedAt,stampText:validity.text,fresh:validity.fresh,locked:validity.fresh?(locked?true:unlocked?false:null):null};
}
// Shared access model: one normalization per render, no network requests.
function accessTime(stamp,now=Date.now()){
 const t=Date.parse(stamp);return !Number.isFinite(t)?{fresh:false,text:'時間未知'}:t>now?{fresh:false,text:'時間異常'}:now-t>1800000?{fresh:false,text:'較舊'}:{fresh:true,text:'車端回報'};
}
const accessLabels={lock:'中央門鎖',bonnet:'引擎蓋',trunk:'尾門',sunRoof:'天窗',frontLeftDoor:'左前車門',frontLeftWindow:'左前車窗',frontRightDoor:'右前車門',frontRightWindow:'右前車窗',rearLeftDoor:'左後車門',rearLeftWindow:'左後車窗',rearRightDoor:'右後車門',rearRightWindow:'右後車窗'};
function buildVehicleAccessState(fields=[],now=Date.now()){
 const state={lock:accessValue(fields.filter(f=>f.id==='door_lock'),true,now)};
 for(const part of ['bonnet','trunk'])state[part]=accessState(fields,part,['doors'],now);
 state.sunRoof=accessState(fields,'sunRoof',['windows','doors'],now);
 for(const part of ['frontLeft','frontRight','rearLeft','rearRight']){state[part+'Door']=accessState(fields,part,['doors'],now);state[part+'Window']=accessState(fields,part,['windows'],now);}
 return state;
}
// Retain last confirmed state across unknown data; ignore older/duplicate reports.
function compareVehicleAccess(state,previous){
 const events=[];
 for(const [key,value] of Object.entries(state)){
  if(!value.fresh||value.tone==='unknown')continue;
  const t=Date.parse(value.stamp),old=previous.get(key),bad=['open','warn'].includes(value.tone);
  if(old&&t<=old.time)continue;
  if(bad&&(!old||old.tone!==value.tone||old.label!==value.label))events.push({key,kind:'alert',message:accessLabels[key]+'：'+value.label,stamp:value.stamp});
  if(!bad&&old&&['open','warn'].includes(old.tone))events.push({key,kind:'recovery',message:accessLabels[key]+'：異常解除（'+value.label+'）',stamp:value.stamp});
  previous.set(key,{tone:value.tone,label:value.label,time:t});
 }
 return events;
}
function statusIcon(kind,tone,payload={}){
 const icons={
  window:{ok:'<path d="M4 7h16l2 10H2z"/><path d="M8 10h8m-7 4h6"/>',open:'<path d="M4 7h16l2 10H2z"/><path d="M12 7v10"/><path d="M9 9h6"/><path d="M7 15h8"/>',warn:'<path d="M4 7h16l2 10H2z"/><path d="M12 8v5"/><circle cx="12" cy="16.5" r="1" fill="currentColor" stroke="none"/>',unknown:'<path d="M4 7h16l2 10H2z"/><path d="M9 11c1-2 5-2 6 0 1 2-1 3-2 4"/><circle cx="12" cy="17" r="1" fill="currentColor" stroke="none"/>'},
  climate:{ok:'<circle cx="12" cy="12" r="2"/><path d="M12 10c-5-5-2-9 1-7 3 1 2 5-1 7zm2 2c5-5 9-2 7 1-1 3-5 2-7-1zm-2 2c5 5 2 9-1 7-3-1-2-5 1-7zm-2-2c-5 5-9 2-7-1 1-3 5-2 7 1z"/>',warn:'<circle cx="12" cy="12" r="2"/><path d="M12 10c-5-5-2-9 1-7 3 1 2 5-1 7zm2 2c5-5 9-2 7 1-1 3-5 2-7-1zm-2 2c5 5 2 9-1 7-3-1-2-5 1-7zm-2-2c-5 5-9 2-7-1 1-3 5-2 7 1z"/>',open:'<circle cx="12" cy="12" r="2"/><path d="M12 10c-5-5-2-9 1-7 3 1 2 5-1 7zm2 2c5-5 9-2 7 1-1 3-5 2-7-1zm-2 2c5 5 2 9-1 7-3-1-2-5 1-7zm-2-2c-5 5-9 2-7-1 1-3 5-2 7 1z"/>',unknown:'<path d="M12 3v2m0 14v2m9-9h-2M5 12H3m15.36 6.36-1.41-1.41M7.05 7.05 5.64 5.64m12.72 0-1.41 1.41M7.05 16.95l-1.41 1.41"/><circle cx="12" cy="12" r="3"/>'},
  battery:{value:(pct)=>{const p=Math.max(0,Math.min(100,Number.isFinite(pct)?pct:0));const w=2+Math.round(p*0.14);return `<rect x="2" y="6" width="18" height="12" rx="3"/><path d="M22 10v4"/><rect x="4" y="8" width="${w}" height="8" rx="1.6" fill="currentColor" stroke="none" opacity=".85"/>`;},unknown:'<rect x="2" y="6" width="18" height="12" rx="3"/><path d="M22 10v4"/><path d="M10.5 10.5c.4-.8 1.3-1.5 2.6-1.5 1.8 0 3 1.1 3 2.7 0 1.2-.7 1.9-1.8 2.6-.7.4-1.1.8-1.1 1.7"/><circle cx="13" cy="17" r="1" fill="currentColor" stroke="none"/>'}
 };
 const art=kind==='battery'?(Number.isFinite(payload.percent)?icons.battery.value(payload.percent):icons.battery.unknown):(icons[kind]?.[tone]||icons[kind]?.unknown||'');
 return `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${art}</svg>`;
}
// Only the reported parking lights are represented; vehicle left/right, not viewer left/right.
function parkingLightState(fields,side,now=Date.now()){
 const location=side==='left'?'左側':'右側';
 const matches=fields.filter(f=>f.id==='lights'&&[location+' 停車燈狀態',location+'停車燈狀態'].includes(f.label));
 const unknown=(label='未回報',stamp=null,stampText='')=>({label,tone:'unknown',stamp,stampText});
 if(!matches.length)return unknown();
 const time=f=>{const t=Date.parse(f.capturedAt);return Number.isFinite(t)?t:-Infinity;};
 const latest=Math.max(...matches.map(time)), rows=matches.filter(f=>time(f)===latest), f=rows[0];
 const decode=r=>r.quality!=='ok'?'unknown':['on','運作中','亮起','開啟','已開啟'].includes(r.display)?'on':['off','已關閉','熄滅','關閉'].includes(r.display)?'off':'unknown';
 const states=new Set(rows.map(decode));
 if(rows.some(r=>r.quality==='conflict')||states.size!==1)return unknown('回報不一致',f.capturedAt,'回報不一致');
 const value=decode(f);
 if(value==='unknown')return unknown('未知',f.capturedAt,'無法確認狀態');
 if(!Number.isFinite(latest)||latest>now||now-latest>1800000)return unknown(value==='on'?'上次亮起（待確認）':'上次熄滅（待確認）',f.capturedAt,!Number.isFinite(latest)?'時間未知':latest>now?'時間異常':'較舊');
 return {label:value==='on'?'亮起':'熄滅',tone:value==='on'?'warn':'ok',stamp:f.capturedAt,stampText:'車端回報'};
}
function parkingLightArtwork(lights){
 // Photo is a static reference, not a live image. Vehicle left = viewer right.
 const tone=s=>['ok','warn','unknown'].includes(s?.tone)?s.tone:'unknown';
 const lamp=(side,mirror)=>`<g transform="${mirror?'translate(560 0) scale(-1 1)':''}"><g class="q6-lamp" data-side="${side}" data-state="${tone(lights[side])}"><path class="q6-photo-lamp-shade" d="M45 164Q53 165 65 172L154 190Q139 206 111 206L65 196Q44 189 45 164Z"/><path class="q6-lamp-glow" d="M53 178Q92 193 145 194"/><path class="q6-lamp-halo" d="M53 178Q92 193 145 194"/><path class="q6-lamp-core" d="M53 178Q92 193 145 194"/><path class="q6-lamp-segments" d="M56 181l6 2m5 2 6 2m5 1 6 2m5 1 6 1m5 1 6 1m5 0 6 1m5 0 6 0"/></g></g>`;
 return `<svg class="q6-light-illustration q6-photo-front" viewBox="0 0 560 420" role="img" aria-label="Audi Q6 e-tron 正視參考圖，左右停車燈狀態以文字及標示為準"><defs><filter id="q6FrontBloom" x="-35%" y="-130%" width="170%" height="360%"><feGaussianBlur stdDeviation="6"/></filter><filter id="q6FrontSoft" x="-30%" y="-80%" width="160%" height="260%"><feGaussianBlur stdDeviation="2.5"/></filter></defs>
 <image href="images/q6-front.png?v=3.5" x="0" y="10" width="560" height="382.97" preserveAspectRatio="xMidYMid meet"/>
 ${lamp('right',false)}${lamp('left',true)}
 <text x="280" y="397" text-anchor="middle" fill="var(--muted)" font-size="15">車頭正視圖 · 圖片示意</text></svg>`;
}
function accessDiagram(fields,state=buildVehicleAccessState(fields),includeLights=true){
 const lights={left:parkingLightState(fields,'left'),right:parkingLightState(fields,'right')};
 const lock=state.lock;
 const el=(tag,cls,content)=>{const e=document.createElement(tag);e.className=cls;if(content!==undefined)e.textContent=content;return e;};
 const row=(label,s,kind='')=>{const r=el('div','access-item');r.dataset.state=s.tone;if(kind)r.dataset.kind=kind;const head=el('div','access-item-head');if(kind){const icon=el('span','access-item-icon');icon.innerHTML=statusIcon(kind,s.tone);head.append(icon);}head.append(el('span','access-item-label',label));r.append(head,el('strong','access-value',s.label));const meta=s.stamp?date(s.stamp)+' · '+(s.stampText||age(s.stamp)):(s.stampText||'無車端時間');r.append(el('small','access-time',meta));return r;};
 const wrap=el('div','access-overview');
 const banner=el('div','access-lock');banner.append(row('中央門鎖',lock),el('p','access-lock-note','門鎖與門窗開閉分開判讀。'));wrap.append(banner);
 const layout=el('div','access-layout');
 const hood=el('div','access-end access-front');hood.append(row('引擎蓋',state.bonnet));layout.append(hood);
 const side=(dir,title)=>{const s=el('div','access-side access-'+dir);for(const half of ['front','rear']){const part=half+(dir==='left'?'Left':'Right');const card=el('div','access-side-card');card.append(el('div','access-side-title',title+(half==='front'?'前':'後')),row('車門',state[part+'Door']),row('車窗',state[part+'Window'],'window'));s.append(card);}return s;};
 layout.append(side('left','左'));
 const car=el('div','access-car');
 // The unified guard page uses this artwork and the shared safety state.
 const part=(key,d)=>{const tone=['ok','open','warn','unknown'].includes(state[key]?.tone)?state[key].tone:'unknown';return `<path class="access-part state-${tone}" data-part="${key}" d="${d}"><title>${accessLabels[key]}</title></path>`;};
 car.innerHTML=`<svg class="q6-photo-top" viewBox="0 0 220 440" role="img" aria-label="Audi Q6 e-tron 俯視參考圖，車頭朝上，各部位狀態見周圍文字">
 <path d="M110 4l-7 11h14z" fill="var(--muted)"/><text x="110" y="29" text-anchor="middle" fill="var(--muted)" font-size="12">車頭</text>
 <image href="images/q6-top.png?v=3.5" x="4" y="38" width="212" height="351.67" preserveAspectRatio="xMidYMid meet"/>
 ${part('bonnet','M46 66 Q110 40 174 66 L177 119 Q110 105 43 119Z')}
 ${part('frontLeftDoor','M36 169 L43 165 L49 222 L37 222Z')}${part('frontRightDoor','M184 169 L177 165 L171 222 L183 222Z')}
 ${part('rearLeftDoor','M37 228 L49 228 L49 316 L42 337 L37 310Z')}${part('rearRightDoor','M183 228 L171 228 L171 316 L178 337 L183 310Z')}
 ${part('frontLeftWindow','M48 165 L54 169 L59 222 L52 222Z')}${part('frontRightWindow','M172 165 L166 169 L161 222 L168 222Z')}
 ${part('rearLeftWindow','M52 228 L59 228 L59 309 L52 324Z')}${part('rearRightWindow','M168 228 L161 228 L161 309 L168 324Z')}
 ${part('sunRoof','M76 186 Q110 179 144 186 L144 317 Q110 320 76 317Z')}
 ${part('trunk','M48 350 Q110 369 172 350 L177 371 Q110 387 43 371Z')}
 <text x="110" y="411" text-anchor="middle" fill="var(--muted)" font-size="12">車尾</text></svg>`;
 layout.append(car,side('right','右'));
 const rear=el('div','access-end access-rear');rear.append(row('尾門',state.trunk));layout.append(rear);wrap.append(layout);
 const roof=el('div','access-roof');roof.append(row('天窗（如有配備）',state.sunRoof,'window'));wrap.append(roof);
 const lightWrap=el('section','light-overview');lightWrap.append(el('h4','light-title','車燈狀態'));
 const lightLayout=el('div','light-layout');
 const lightRow=(label,s)=>{const r=el('div','access-item light-item');r.dataset.state=s.tone;r.append(el('span','access-item-label',label),el('strong','access-value',s.label));const meta=s.stamp?date(s.stamp)+' · '+(s.stampText||age(s.stamp)):(s.stampText||'無車端時間');r.append(el('small','access-time',meta));return r;};
 const frontCar=el('div','light-car q6-light-stage');
 frontCar.innerHTML=parkingLightArtwork(lights);
 lightLayout.append(frontCar);
 const lightCards=el('div','q6-light-cards');
 // Display order mirrors the image: vehicle right is on the viewer's left.
 lightCards.append(lightRow('右側停車燈',lights.right),lightRow('左側停車燈',lights.left));
 lightLayout.append(lightCards);lightWrap.append(lightLayout);
 const lightLegend=el('div','access-legend light-legend');for(const [tone,label] of [['warn','亮起'],['ok','熄滅'],['unknown','未知／較舊']]){const l=el('span','access-legend-item',label);l.dataset.state=tone;lightLegend.append(l);}lightWrap.append(lightLegend,el('p','access-footnote','正視圖為靜態車款參考圖，原圖光影不代表實際燈號。疊加亮光僅示意車端左右停車燈回報（車輛左側位於畫面右側），不代表近光燈、遠光燈或其他燈具。較舊或未知回報不顯示亮光標示。'));
 const legend=el('div','access-legend');for(const [tone,label] of [['ok','已關／已上鎖'],['open','未關閉'],['warn','未上鎖'],['unknown','未知／較舊']]){const l=el('span','access-legend-item',label);l.dataset.state=tone;legend.append(l);}wrap.append(legend,el('p','access-footnote','俯視圖為 Audi Q6 車款參考圖與部位狀態疊加，並非車輛即時影像。未回報或不支援的部位不視為已關閉；各部位時間以車端快照為準。'));if(includeLights)wrap.append(lightWrap);return wrap;
}

function latestField(fields,id){
 const matches=fields.filter(f=>f.id===id);
 if(!matches.length)return null;
 const time=f=>{const t=Date.parse(f.capturedAt);return Number.isFinite(t)?t:-Infinity;};
 return matches.reduce((best,f)=>time(f)>=time(best)?f:best,matches[0]);
}
function setCockpitMeta(target,raw){if(typeof window!=='undefined'&&typeof window.cockpitCompactMeta==='function')window.cockpitCompactMeta(target,raw);else if(typeof target==='string')text(target,raw);else if(target)target.textContent=raw;}
function fieldMeta(f){
 if(!f)return '尚無車端回報';
 return '車端 '+date(f.capturedAt)+' · '+age(f.capturedAt)+(f.quality==='ok'?'':' · '+({inferred:'推測欄位',missing:'未提供',invalid:'無效',conflict:'回報不一致',unrecognized:'未知狀態'}[f.quality]||'資料異常'));
}
function parseBatteryPercent(display){
 const m=typeof display==='string'&&display.trim().match(/^(\d+(?:\.\d+)?)\s*%$/);
 if(!m)return null;
 const n=Number(m[1]);return Number.isFinite(n)&&n>=0&&n<=100?n:null;
}
function chargingFlags(charging,plug,now=Date.now()){
 const fresh=f=>{const t=Date.parse(f?.capturedAt);return f?.quality==='ok'&&Number.isFinite(t)&&t<=now&&now-t<=1800000;};
 const c=fresh(charging)?charging.display:null,p=fresh(plug)?plug.display:null;
 const disconnected=p==='未連接';
 const active=c==='充電中'&&!disconnected;
 return {active,connected:!disconnected&&(p==='已連接'||active),disconnected};
}
function energyOverview(fields){
 const ids=['battery','range','charging','charge_power','charge_remaining','target_soc','plug','charge_led','charge_scenario','charge_settings_state','target_reachable','available_charge_modes','charge_type'];
 const data=Object.fromEntries(ids.map(id=>[id,latestField(fields,id)]));
 const percent=data.battery?.quality==='ok'?parseBatteryPercent(data.battery.display):null;
 const flags=chargingFlags(data.charging,data.plug);
 const connected=flags.connected? 'connected' : flags.disconnected? 'disconnected' : 'unknown';
 const el=(tag,cls,content)=>{const e=document.createElement(tag);e.className=cls;if(content!==undefined)e.textContent=content;return e;};
 const item=(label,f,accent='')=>{const d=el('div','energy-item'+(accent?' '+accent:''));d.append(el('span','energy-item-label',label),el('strong','energy-value',f?.display||'—'),el('small','energy-time',fieldMeta(f)));return d;};
 const wrap=el('div','energy-overview');
 const state=el('div','energy-state');
 state.dataset.state=flags.active?'active':connected;
 state.append(el('div','energy-state-title',flags.active?'車端回報充電中':connected==='connected'?'已接上充電線':connected==='disconnected'?'充電線未連接':'充電狀態待確認'),el('div','energy-state-text',data.charging?.display||'尚未回報充電狀態'));
 wrap.append(state);
 const layout=el('div','energy-layout');
 const left=el('div','energy-side');
 left.append(item('電池電量',data.battery,'energy-featured'),item('電池續航',data.range),item('充電目標',data.target_soc));
 const center=el('div','energy-hero energy-hero-icons');
 const batteryWidth=percent==null?0:Math.max(0,Math.min(100,percent));
 const led=data.charge_led,ledAt=Date.parse(led?.capturedAt),ledFresh=led?.quality==='ok'&&Number.isFinite(ledAt)&&ledAt<=Date.now()&&Date.now()-ledAt<=1800000;
 const ledColor=ledFresh?({'綠色':'green','紅色':'red','白色':'white','黃色':'yellow','藍色':'blue','熄滅':'off'}[led.display]||'unknown'):'unknown';
 center.innerHTML=`<svg viewBox="0 0 600 260" role="img" aria-label="SUV 側視與充電樁示意，非實車影像"><defs><linearGradient id="sidePaint" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fafbfd"/><stop offset=".5" stop-color="#dce2e8"/><stop offset="1" stop-color="#a6b1bf"/></linearGradient><linearGradient id="sideGlass" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#60788b"/><stop offset=".45" stop-color="#233340"/><stop offset="1" stop-color="#121b24"/></linearGradient><linearGradient id="sidePillar" x1="0" x2="1"><stop stop-color="#f5f7f9"/><stop offset="1" stop-color="#9eacbb"/></linearGradient><g id="sideWheel"><circle r="25" fill="#20262e" stroke="#10151c" stroke-width="2"/><circle r="17.5" fill="#b7c2cd" stroke="#e2e8ee" stroke-width="1.2"/><circle r="14.5" fill="#404b58"/><g fill="#c6cfd8"><path d="M-2-15L5-15 3-4 0 0-4-2Z"/><path d="M-2-15L5-15 3-4 0 0-4-2Z" transform="rotate(72)"/><path d="M-2-15L5-15 3-4 0 0-4-2Z" transform="rotate(144)"/><path d="M-2-15L5-15 3-4 0 0-4-2Z" transform="rotate(216)"/><path d="M-2-15L5-15 3-4 0 0-4-2Z" transform="rotate(288)"/></g><circle r="4.5" fill="#bbc6d1" stroke="#536172"/></g></defs>
 <path d="M25 191H573" stroke="var(--line)" stroke-width="1.5"/>
 <g class="side-profile"><ellipse cx="216" cy="185" rx="182" ry="7" fill="#080e17" opacity=".14"/>
 <path d="M41 153L47 124Q51 115 66 111L113 101 148 67Q161 54 189 53L291 53Q324 53 343 68L373 99 384 117 389 147 386 164 365 169H60L40 161Z" fill="url(#sidePaint)" stroke="#758392" stroke-width="1.5" stroke-linejoin="round"/>
 <path d="M51 151L69 149Q79 131 103 131Q128 131 137 157H283Q292 131 317 131Q342 131 352 158L382 151 386 164 366 169H61L40 161Z" fill="#313b47"/>
 <path d="M123 101L154 71Q165 60 190 60H287Q317 60 334 74L358 101Z" fill="url(#sideGlass)" stroke="#7b8b99" stroke-width="1.1"/>
 <path d="M198 60L194 102M267 60L271 102M318 64L332 101" stroke="#141d26" stroke-width="6"/>
 <path d="M124 103H362" stroke="#eaf0f5" stroke-width="2"/>
 <path d="M172 49H293Q310 49 323 54" fill="none" stroke="#687583" stroke-width="3.5" stroke-linecap="round"/>
 <path d="M54 123L88 116 84 123 54 131Z" fill="#effcff" stroke="#7998ae" stroke-width="1"/><path d="M359 108L380 113 383 121 359 117Z" fill="#b92b41"/>
 <path d="M149 104L143 149M215 103L215 153M283 103L281 150" fill="none" stroke="#8796a6" stroke-width="1.1" opacity=".85"/>
 <path d="M54 135Q204 115 377 129M144 148H279" stroke="#f8fafc" stroke-width="1.4" fill="none" opacity=".9"/>
 <path d="M174 114h16M245 114h16" stroke="#7b8794" stroke-width="2.5" stroke-linecap="round"/><path d="M139 100L151 99Q157 100 155 106L144 110 138 106Z" fill="#dbe3eb" stroke="#7d8996" stroke-width="1.1"/>
 <path d="M147 160H277" stroke="#a4b2c2" stroke-width="2" stroke-linecap="round"/>
 <use href="#sideWheel" x="103" y="164"/><use href="#sideWheel" x="317" y="164"/>
 <rect x="352" y="128" width="13" height="10" rx="2.5" fill="${flags.connected?'var(--charge-line)':'#9aa8b5'}" stroke="#76828e" stroke-width=".8"/><circle cx="358" cy="124" r="4" class="charge-port-led led-${ledColor}${flags.active&&ledColor==='green'?' led-active':''}"/>
 </g>
 <g class="side-charger"><rect x="483" y="181" width="62" height="9" rx="3" fill="var(--charge-car-stroke)"/><rect x="492" y="52" width="44" height="131" rx="9" fill="var(--charge-charger)" stroke="var(--charge-charger-stroke)" stroke-width="2"/><rect x="500" y="64" width="28" height="37" rx="5" fill="#202d39"/><path d="M516 70l-8 13h7l-3 11 13-16h-8l4-8Z" fill="${flags.active?'var(--charge-line)':'#a8b6c4'}"/><rect x="504" y="111" width="20" height="4" rx="2" fill="${flags.active?'var(--charge-line)':'var(--muted)'}"/><path d="M536 99Q557 99 557 126V158Q557 173 543 173" fill="none" stroke="var(--charge-car-stroke)" stroke-width="3.5" stroke-linecap="round"/></g>
 ${flags.connected?'<path d="M492 137C460 137 477 179 442 179S411 133 365 133" class="side-cable"/><path d="M492 137C460 137 477 179 442 179S411 133 365 133" class="side-cable-flow'+(flags.active?' is-active':'')+'"/><rect x="361" y="128" width="12" height="10" rx="2" fill="var(--charge-accent)"/>':'<path d="M492 137Q465 137 465 160L465 174" class="side-cable"/><rect x="459" y="171" width="12" height="10" rx="2" fill="var(--charge-accent)"/>'}
 <text x="215" y="32" text-anchor="middle" class="side-caption">Audi Q6 e-tron</text><text x="514" y="32" text-anchor="middle" class="side-caption">充電樁</text>
 <g class="icon-battery"><rect x="145" y="208" width="142" height="20" rx="6" class="battery-shell"/><rect x="288" y="214" width="5" height="8" rx="2" class="battery-tip"/><rect x="149" y="212" width="${batteryWidth*1.34}" height="12" rx="3" class="battery-fill"/><text x="216" y="247" text-anchor="middle" class="side-battery-label"></text></g></svg>`;
 center.querySelector('.side-battery-label').textContent=percent===null?'電量未回報':String(percent)+'%';

 const right=el('div','energy-side');
 right.append(item('充電功率',data.charge_power,'energy-featured'),item('距充電完成',data.charge_remaining),item('充電線',data.plug));
 layout.append(left,center,right);
 wrap.append(layout);
 const legend=el('div','energy-legend');
 const statusChip=el('span','energy-chip '+(flags.active?'charging':connected==='connected'?'connected':'unknown'),flags.active?'充電動態顯示中':connected==='connected'?'已接上充電線':connected==='disconnected'?'充電線未連接':'尚未確認充電線狀態');
 legend.append(statusChip,el('span','energy-hint','圖示為示意介面；電量、功率、剩餘時間與充電線狀態以車端最近回報為準。'));
 wrap.append(legend);const detail=el('div','charge-extra-grid');for(const [id,label] of [['charge_led','充電孔 LED'],['charge_scenario','充電情境'],['charge_type','充電類型'],['charge_settings_state','充電設定狀態'],['target_reachable','充電目標可達性'],['available_charge_modes','可用充電模式']])detail.append(item(label,data[id]));wrap.append(detail);
 return {wrap,shown:new Set(ids)};
}

// Pair coordinates from the same reported source and timestamp. Only the visible parking tab loads Google maps.
function parkingCoordinates(fields){
 const coordinate=(id,limit)=>{const rows=fields.filter(f=>f.id===id);if(rows.length!==1)return null;const f=rows[0];return f.quality==='ok'&&typeof f.number==='number'&&Number.isFinite(f.number)&&Math.abs(f.number)<=limit?f:null;};
 const lat=coordinate('position_lat',90),lon=coordinate('position_lon',180);
 if(!lat||!lon||!lat.path||!lon.path||lat.path.replace(/\/lat$/,'')!==lon.path.replace(/\/lon$/,''))return null;
 if((lat.capturedAt??null)!==(lon.capturedAt??null))return null;
 if(lat.capturedAt&&(!Number.isFinite(Date.parse(lat.capturedAt))||Date.parse(lat.capturedAt)>Date.now()))return null;
 return {lat:lat.number,lon:lon.number,stamp:lat.capturedAt??null};
}
function parkingMapUrl(position){return 'https://www.google.com/maps/search/?'+new URLSearchParams({api:'1',query:position.lat+','+position.lon});}
function parkingNearbyUrl(position){return 'https://www.google.com/maps/search/?'+new URLSearchParams({api:'1',query:'電動車充電站 near '+position.lat+','+position.lon});}
function parkingEmbedUrl(position,key,mode,zoom='15'){
 const coords=position.lat+','+position.lon;
 if(mode!=='place'&&mode!=='search')throw new Error('invalid_map_mode');
 const params={key,q:mode==='place'?coords:'電動車充電站',center:coords,zoom:mode==='place'?'17':(['15','13','11'].includes(zoom)?zoom:'15'),language:'zh-TW'};
 return 'https://www.google.com/maps/embed/v1/'+mode+'?'+new URLSearchParams(params);
}
let parkingLocationKey='',parkingChargeKey='',parkingRawKey='';
function clearParkingFrames(){for(const id of ['parkingLocationFrame','parkingChargeFrame'])$(id).replaceChildren();parkingLocationKey=parkingChargeKey='';}
function clearParking(){clearParkingFrames();$('parkingMaps').hidden=true;$('parkingMore').hidden=true;$('parkingRaw').replaceChildren();parkingRawKey='';$('parkingMapNotice').hidden=true;for(const id of ['parkingMapExternal','parkingChargeExternal'])$(id).removeAttribute('href');}
function setParkingFrame(id,url,title){const frame=document.createElement('iframe');frame.title=title;frame.referrerPolicy='strict-origin-when-cross-origin';frame.allowFullscreen=true;frame.src=url;$(id).replaceChildren(frame);}
function renderParking(){
 if($('parking').hidden){if(parkingLocationKey||parkingChargeKey)clearParkingFrames();return;}
 const fields=snapshot?.fields?.filter(f=>f.group==='position')??[];
 if(status?.mode!=='live'||!accountReady()){clearParking();text('parkingStatus',status?.mode==='simulation'?'離線模擬，不會傳送座標至 Google Maps。':'請先完成 Audi 授權及車輛設定。');return;}
 const position=parkingCoordinates(fields);
 if(!position){clearParking();text('parkingStatus','尚無可確認的成對停車座標，請先讀取車況。');return;}
 text('parkingStatus','最後車端回報：'+(position.stamp?date(position.stamp)+' · '+age(position.stamp):'時間未知')+'（非即時位置）');
 $('parkingMaps').hidden=false;$('parkingMore').hidden=false;
 $('parkingMapExternal').href=parkingMapUrl(position);$('parkingChargeExternal').href=parkingNearbyUrl(position);
 const rawKey=JSON.stringify(fields);if(rawKey!==parkingRawKey){$('parkingRaw').replaceChildren(...fields.map(fieldCard));parkingRawKey=rawKey;}
 $('parkingMapNotice').hidden=false;
 if(!mapsEmbedKey){clearParkingFrames();$('parkingLocationFrame').hidden=true;$('parkingChargeFrame').hidden=true;text('parkingMapNotice','尚未設定 GoogleMapsEmbedApiKey。請使用上方連結開啟 Google Maps，或設定 API Key 後重新啟動服務，即可在此直接顯示兩張地圖。');return;}
 $('parkingLocationFrame').hidden=false;$('parkingChargeFrame').hidden=false;
 text('parkingMapNotice','充電站由 Google Maps 依可見範圍搜尋，非固定半徑或完整清單；實際空位、接頭、功率及費率請向站點確認。若地圖無法載入，請檢查 Key、網路及 Google Cloud 設定，或使用上方連結。');
 const locationUrl=parkingEmbedUrl(position,mapsEmbedKey,'place');const chargeUrl=parkingEmbedUrl(position,mapsEmbedKey,'search',$('parkingZoom').value);
 if(locationUrl!==parkingLocationKey){setParkingFrame('parkingLocationFrame',locationUrl,'最後回報停車位置 Google Maps');parkingLocationKey=locationUrl;}
 if(chargeUrl!==parkingChargeKey){setParkingFrame('parkingChargeFrame',chargeUrl,'停車位置附近電動車充電站 Google Maps');parkingChargeKey=chargeUrl;}
}
$('parkingZoom').onchange=renderParking;
if(typeof MutationObserver==='function')new MutationObserver(renderParking).observe($('parking'),{attributes:true,attributeFilter:['hidden']});
// Fixed SVG paths only; vehicle-provided values are rendered as text, not markup.
const settingIcons={
 charge_mode:['bolt','充電'],preferred_charge_mode:['clock','充電'],navigation_soc:['navigation','充電'],battery_care:['battery','充電'],unlock_charged:['unlock','充電'],ac_current:['plug','充電'],
 windowHeatingEnabled:['window','空調'],climatizationAtUnlock:['unlockFan','空調'],climatisationWithoutExternalPower:['fan','空調'],zoneFrontLeftEnabled:['seatFL','座位'],zoneFrontRightEnabled:['seatFR','座位'],zoneRearLeftEnabled:['seatRL','座位'],zoneRearRightEnabled:['seatRR','座位'],
 profile_name:['pin','充電地點'],profile_minSOC_pct:['battery','充電地點'],'profile_options/usePreferredChargingTimes':['clock','充電地點']
};
const settingPaths={
 bolt:'<path d="M13 2 4 14h7l-1 8 10-12h-7z"/>',clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',navigation:'<path d="m21 3-7 18-3-8-8-3z"/>',battery:'<rect x="2" y="6" width="18" height="12" rx="3"/><path d="M22 10v4m-11-5-2 3h4l-2 3"/>',unlock:'<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0M12 15v2"/>',plug:'<path d="M8 3v5m8-5v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4"/>',window:'<path d="M5 5h14l3 14H2zM8 16c-2-3 2-4 0-7m4 7c-2-3 2-4 0-7m4 7c-2-3 2-4 0-7"/>',unlockFan:'<rect x="3" y="11" width="11" height="10" rx="2"/><path d="M6 11V7a3 3 0 0 1 6 0m5-4v8m-4-4h8m-7-3 6 6m0-6-6 6"/>',fan:'<circle cx="12" cy="12" r="2"/><path d="M12 10c-5-5-2-9 1-7 3 1 2 5-1 7zm2 2c5-5 9-2 7 1-1 3-5 2-7-1zm-2 2c5 5 2 9-1 7-3-1-2-5 1-7zm-2-2c-5 5-9 2-7-1 1-3 5-2 7 1z"/>',pin:'<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0z"/><circle cx="12" cy="10" r="2.5"/>',generic:'<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>'
};
function settingIcon(kind){
 const seats={seatFL:[6,5],seatFR:[14,5],seatRL:[6,13],seatRR:[14,13]};
 const seat=seats[kind];
 const art=seat?'<rect x="3" y="2" width="18" height="20" rx="5"/><path d="M7 3h10"/>'+[[6,5],[14,5],[6,13],[14,13]].map(([x,y])=>`<rect x="${x}" y="${y}" width="4" height="6" rx="1.3"${x===seat[0]&&y===seat[1]?' fill="currentColor"':''}/>`).join(''):settingPaths[kind]||settingPaths.generic;
 return `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${art}</svg>`;
}
function settingTone(f,now=Date.now()){
 const t=Date.parse(f.capturedAt);if(f.quality!=='ok'||!Number.isFinite(t)||t>now||now-t>1800000)return 'unknown';
 if(['啟用','已啟用','開啟','已開啟'].includes(f.display))return 'enabled';
 if(['關閉','已關閉','停用','已停用','未啟用'].includes(f.display))return 'disabled';
 return 'value';
}
function settingsOverview(fields){
 const wrap=document.createElement('div');wrap.className='settings-overview';
 const el=(tag,cls,content)=>{const e=document.createElement(tag);e.className=cls;if(content!==undefined)e.textContent=content;return e;};
 const buckets=new Map();for(const f of fields){const [kind,category]=Object.hasOwn(settingIcons,f.id)?settingIcons[f.id]:['generic','其他'];if(!buckets.has(category))buckets.set(category,[]);buckets.get(category).push([f,kind]);}
 for(const category of ['充電','空調','座位','充電地點','其他']){
  if(!buckets.has(category))continue;const section=el('section','settings-category');section.append(el('h4','settings-category-title',category));const grid=el('div','settings-grid');
  for(const [f,kind] of buckets.get(category)){
   const card=el('div','setting-card');card.dataset.state=settingTone(f);const icon=el('span','setting-icon');icon.innerHTML=settingIcon(kind);
   const body=el('div','setting-body');body.append(el('span','setting-label',f.label),el('strong','setting-value',f.display??'—'));
   const meta=el('small','setting-meta');setCockpitMeta(meta,fieldMeta(f));card.append(icon,body,meta);grid.append(card);
  }section.append(grid);wrap.append(section);
 }
 wrap.append(el('p','settings-note','唯讀設定 · 啟用表示車內設定已開啟，不代表功能正在運作。'));return wrap;
}

// Fixed icon paths for read-only vehicle telemetry; never interpolate API data into SVG.
const telemetryIcons={climate_mode:'fan',climate:'fan',climate_remaining:'clock',climate_target:'thermometer',climate_target_f:'thermometer',mileage:'odometer',inspection_days:'calendarService',inspection_km:'service',oil_days:'oil',oil_km:'oil'};
Object.assign(settingPaths,{
 thermometer:'<path d="M9 14V5a3 3 0 0 1 6 0v9a5 5 0 1 1-6 0zM12 10v8"/><circle cx="12" cy="18" r="1.5" fill="currentColor"/>',
 odometer:'<path d="M3 17a9 9 0 1 1 18 0M5 12l2 1m5-5v2m7 2-2 1m-5 4 4-5"/><rect x="7" y="18" width="10" height="3" rx="1"/>',
 calendarService:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18m-13 5 3 3 5-5"/>',
 service:'<path d="M14 6a5 5 0 0 0-6-3l3 3-4 4-3-3a5 5 0 0 0 6 6l7 8a2.8 2.8 0 0 0 4-4l-8-7a5 5 0 0 0 1-4z"/>',
 oil:'<path d="M3 10h12l4-4 3 2-4 7H5L2 12zM7 10V6h5v4m7 8c0 2-3 3-3 0 0-1 1.5-3 1.5-3s1.5 2 1.5 3z"/>'
});
function telemetryOverview(fields){
 const grid=document.createElement('div');grid.className='settings-grid telemetry-grid';
 const el=(tag,cls,content)=>{const e=document.createElement(tag);e.className=cls;if(content!==undefined)e.textContent=content;return e;};
 for(const f of fields){
  const card=el('div','setting-card telemetry-card');let tone=settingTone(f);
  if(f.id==='climate'&&tone!=='unknown'&&['運作中','啟動','已啟動','開啟','已開啟'].includes(f.display))tone='enabled';
  card.dataset.state=tone;
  const icon=el('span','setting-icon');icon.innerHTML=settingIcon(Object.hasOwn(telemetryIcons,f.id)?telemetryIcons[f.id]:'generic');
  const body=el('div','setting-body');body.append(el('span','setting-label',f.id==='oil_days'?'距換油保養（天數）':f.id==='oil_km'?'距換油保養（里程）':f.label),el('strong','setting-value',f.display??'—'));
  card.append(icon,body,el('small','setting-meta',fieldMeta(f)));grid.append(card);
 }
 return grid;
}

// Keep the latest raw vehicle memories separate from filtered SQLite statistics.
function isChargingSetting(f){return f.group==='settings'&&['充電','充電地點'].includes(settingIcons[f.id]?.[1]);}
function renderMovedFields(authorized){
 const fields=snapshot?.fields??[];
 const climateSettings=new Set(['windowHeatingEnabled','climatizationAtUnlock','zoneFrontLeftEnabled','zoneFrontRightEnabled','zoneRearLeftEnabled','zoneRearRightEnabled']);
 const settings=fields.filter(f=>f.group==='settings'&&!climateSettings.has(f.id));
 const other=settings.filter(f=>!isChargingSetting(f));
 const placeholder=label=>{const p=document.createElement('p');p.className='placeholder';p.textContent=label;return p;};
 $('vehicleFunctions').replaceChildren();$('vehicleFunctions').closest('.vehicle-functions').hidden=true;const extraClimate=$('v741OtherClimateSettings');extraClimate.replaceChildren(...(authorized&&other.length?[settingsOverview(other)]:[]));extraClimate.hidden=!authorized||!other.length;
 for(const [kind,id,label] of [['climate','vehicleClimate','尚無車端空調回報。'],['maintenance','vehicleMaintenance','尚無車端里程與保養回報。']]){
  const rows=fields.filter(f=>f.group===kind&&f.id!=='climate_target_f');
  $(id).replaceChildren(rows.length?telemetryOverview(rows):placeholder(label));
 }
 for(const [kind,id] of [['trip_short','tripLatestShortFields'],['trip_long','tripLatestLongFields']]){
  const rows=fields.filter(f=>f.group===kind&&f.id!=='climate_target_f');
  $(id).replaceChildren(...(rows.length?rows.map(fieldCard):[placeholder('尚無車端回報。')]));
 }
}
function renderFields(access=buildVehicleAccessState(snapshot?.fields??[]),authorized=true){const details=$('fields'),energy=$('energyFields');const key=authorized+':'+JSON.stringify(access)+':'+JSON.stringify(snapshot)+':'+Boolean(mapsEmbedKey)+':'+Math.floor(Date.now()/30000);if(key===lastSnapshotKey)return;lastSnapshotKey=key;renderMovedFields(authorized);const expanded=new Set([...details.querySelectorAll('details[open]'),...energy.querySelectorAll('details[open]')].map(x=>x.dataset.group));details.replaceChildren();energy.replaceChildren();if(!snapshot?.fields?.length){for(const [container,label] of [[details,'尚無車況資料。'],[energy,'尚無充電與續航資料。']]){const p=document.createElement('p');p.className='placeholder';p.textContent=label;container.append(p);}const group=document.createElement('article');group.className='field-group wide';const heading=document.createElement('h3');heading.textContent='門窗與門鎖';group.append(heading,accessDiagram([],access));details.append(group);return;}
 for(const [id,label] of groups){const container=id==='energy'?energy:details;const fields=(id==='access'||id==='energy')&&!authorized?[]:snapshot.fields.filter(f=>f.group===id);if(!fields.length&&id!=='access'&&id!=='energy')continue;const group=document.createElement('article');group.className='field-group'+(['access','energy'].includes(id)?' wide':'');const heading=document.createElement('h3');heading.textContent=label;group.append(heading);if(id==='access'){group.append(accessDiagram(fields,access));if(fields.length){const det=document.createElement('details');det.dataset.group=id;det.open=expanded.has(id);const sum=document.createElement('summary');sum.textContent='門窗與車燈原始明細（'+fields.length+' 項）';const sub=document.createElement('div');sub.className='metrics';fields.forEach(f=>sub.append(fieldCard(f)));det.append(sum,sub);group.append(det);}container.append(group);continue;}if(id==='energy'){const summaryIds=new Set(['battery','range','total_range','charging','charge_power','charge_remaining','target_soc','plug']);const main=fields.filter(f=>!summaryIds.has(f.id)&&f.label!=='總預估續航');const chargeSettings=authorized?snapshot.fields.filter(isChargingSetting):[];heading.remove();const det=document.createElement('details');det.dataset.group=id;det.open=expanded.has(id);const sum=document.createElement('summary');sum.textContent='充電更多資料（'+(main.length+chargeSettings.length)+' 項）';const sub=document.createElement('div');sub.className='metrics';main.forEach(f=>sub.append(fieldCard(f)));if(!main.length&&!chargeSettings.length){const note=document.createElement('p');note.className='placeholder';note.textContent='尚無額外充電明細。';sub.append(note);}det.append(sum,sub);if(chargeSettings.length)det.append(settingsOverview(chargeSettings));det.append(v742ChargeControl(fields));group.append(det);container.append(group);continue;}const grid=document.createElement('div');grid.className='metrics';let main=fields.filter(f=>primary.has(f.id));let extra=fields.filter(f=>!main.includes(f));if(main.length===0){main=extra;extra=[];}main.forEach(f=>grid.append(fieldCard(f)));group.append(grid);if(extra.length){const det=document.createElement('details');det.dataset.group=id;det.open=expanded.has(id);const sum=document.createElement('summary');sum.textContent=(id==='access'?'門窗與車燈明細':'更多資料')+'（'+extra.length+' 項）';const sub=document.createElement('div');sub.className='metrics';extra.forEach(f=>sub.append(fieldCard(f)));det.append(sum,sub);group.append(det);}container.append(group);}}
function minutes(s){return s==null?'—':Math.ceil(Math.max(0,s)/60)+' 分';}
function remoteClimateTone(value){return value==='運作中'?'warn':value==='已關閉'?'ok':'unknown';}
function updateRemoteMetricIcons(climateText,batteryValue){
 const climateTone=remoteClimateTone(climateText),cIcon=$('climateIcon'),cMetric=$('climateMetric');
 if(cIcon)cIcon.innerHTML=statusIcon('climate',climateTone);
 if(cMetric)cMetric.dataset.state=climateTone;
 const pct=parseBatteryPercent(batteryValue),bTone=Number.isFinite(pct)?(pct<=20?'open':pct<=40?'warn':'ok'):'unknown',bIcon=$('batteryIcon'),bMetric=$('batteryMetric');
 if(bIcon)bIcon.innerHTML=statusIcon('battery',bTone,{percent:pct});
 if(bMetric)bMetric.dataset.state=bTone;
}
function driveModel(o,authorized){
 const state=authorized?o?.driveState:null, stamp=Date.parse(o?.driveAt??'');
 const fresh=Number.isFinite(stamp)&&Date.now()-stamp<=180000&&stamp<=Date.now();
 if(state==='on'&&fresh)return {state:'on',label:'車輛運作中',reason:msg('vehicle_running')};
 if(state==='off'&&fresh)return {state:'off',label:'車輛已熄火',reason:''};
 return {state:'unknown',label:'車輛狀態未知',reason:!status.driveMappingConfigured&&status.mode!=='simulation'?'尚未設定經實車驗證的 DriveStatus 欄位（手動空調由 Audi 驗證）':state==='on'||state==='off'?msg('drive_stale'):msg('drive_unknown')};
}
function renderClimateCommand(o,authorized){
 const panel=$('climateCommandPanel'),m=status.climateCommand;if(!panel)return;panel.hidden=!authorized||!m;if(panel.hidden)return;
 const title=m.command==='start'?'開啟空調':'關閉空調';const cloud={not_checked:'尚未查詢',accepted:'已接收',in_progress:'處理中',successful:'原廠回報成功',failed:'原廠回報失敗',not_listed:'找不到本次指令',no_request_id:'未提供 Request ID',pending_unavailable:'暫時無法查詢',unrecognized:'無法辨識'};
 const pending=['preflight','waking','wake_confirming','wake_cooldown_rechecking','wake_rechecking','wake_cloud_only','preparing_temperature','submitting','confirming','accepted'].includes(m.result),uncertain=m.result==='vehicle_unconfirmed';
 const result=m.result==='already_on'?'目前已啟用，未送出開啟指令':m.result==='already_off'?'目前已關閉，未送出關閉指令':m.result==='already_on_after_temperature'?'溫度處理後空調已啟用，未送出開啟指令':m.result==='vehicle_state_reconciled'?'後續車況確認 OFF（原指令未確認）':m.result==='vehicle_confirmed'?'車端確認完成':pending?'確認中':uncertain?'結果未確認（非失敗）':m.result==='failed'||m.result==='audi_command_failed'?'執行失敗':m.result==='cancelled'?'操作取消':'操作未完成';
 panel.dataset.result=m.result;text('climateCommandResult',title+'：'+result);
 text('climateCloudResult','Audi：'+(cloud[m.cloudState]||'未知')+(m.polls?' · 第 '+m.polls+' 次查詢':'')+(m.httpStatus?' · HTTP '+m.httpStatus:'')+(m.audiCode?' · Audi '+m.audiCode:''));
 const p=m.lastPoll,e=p?.confirmation;const reasons={timestamp_missing:'車端未提供時間戳',timestamp_future:'車端時間晚於目前時間',timestamp_stale:'車端回報已過期',timestamp_not_after_command:'車端回報不晚於本次指令',timestamp_not_newer_than_watermark:'車端回報不晚於已確認的時間戳',state_unknown:'空調狀態未知',target_not_reached:'尚未回報目標空調狀態',remaining_time_unknown:'剩餘時間未知',confirmed:'已取得新車端回報'};
 const details=[];if(p?.climateState==='on'||p?.climateState==='off')details.push('查詢時回報：'+(p.climateState==='on'?'ON':'OFF'));if(p?.capturedAt)details.push(date(p.capturedAt));if(e?.reason)details.push(reasons[e.reason]||'尚未確認');if(m.reconciledCapturedAt)details.push('後續 OFF 回報：'+date(m.reconciledCapturedAt));if(uncertain)details.push('請先讀取車況或查看 myAudi，勿重複送出');text('climateConfirmDetail',details.join(' · '));
}
function render(){if(!status)return;const sim=status.mode==='simulation',o=status.observation??snapshot?.observation,c=status.camper,authorized=sim||accountReady();
 text('vehicleTitle','智慧中心');
 text('modeNote',sim?'目前為離線模擬，所有數據均為示範值，不連線 Audi。':status.controlsEnabled?'':'實車控制已停用（唯讀模式）。');
 $('modeNote').hidden=!sim&&status.controlsEnabled;
 text('auth',sim?'離線模擬':authState.blocked?'需重新授權':authorized?(status.vehicleConfigured?(typeof authState.displayName==='string'&&authState.displayName.trim()?Array.from(authState.displayName.trim())[0]+'，歡迎回來':'歡迎回來'):'尚未設定車輛'):'尚未登入 Audi');
 $('liveSettings').hidden=sim;$('simSettings').hidden=!sim;
 text('setup',sim?'使用獨立模擬資料庫。':status.vehicleConfigured?'已設定車輛':'尚未設定 VIN');text('authDetail',sim?'不使用 Audi Token。':authState.blocked?'Audi 授權不可用，請重新登入。':authState.hasTokens?'已保存授權；憑證到期時間：'+date(authState.expiresAt):'請先設定 VIN，並透過官方登入頁面授權。');
 const b=o?.battery;text('battery',b==null?'—':`${b.toFixed(1).replace(/\.0$/,'')}%`);setCockpitMeta('batteryAt',o?.batteryAt?'車端 '+date(o.batteryAt)+' · '+age(o.batteryAt):'尚無車端回報');const climateState=reportedClimateState(o,authorized);const climate=climateState==='on'?'運作中':climateState==='off'?'已關閉':'未知';text('climateState',climate);text('v764CampClimate',climate);text('climateDetail',o?.capturedAt?'車端最後回報 '+date(o.capturedAt)+' · '+(Date.now()-Date.parse(o.capturedAt)>180000?'資料已超過 3 分鐘':age(o.capturedAt)):'尚無車端回報');renderClimateCommand(o,authorized);updateRemoteMetricIcons(climate,b==null?'—':`${b.toFixed(1).replace(/\.0$/,'')}%`);const drive=driveModel(o,authorized);if($('driveState')){$('driveState').dataset.state=drive.state;text('driveState',drive.label);setCockpitMeta('driveDetail',drive.reason||(o?.driveAt?'車端 '+date(o.driveAt)+' · '+age(o.driveAt):'尚無車端回報'));}text('queryAt',snapshot?.savedAt?'上次查詢：'+date(snapshot.savedAt):'上次查詢：尚未查詢');
 const access=buildVehicleAccessState(authorized?(snapshot?.fields??[]):[]);renderFields(access,authorized);v742Render(authorized);v743Render(authorized);renderParking();if(typeof window!=='undefined'&&typeof window.renderSmartCenter==='function')window.renderSmartCenter({status,observation:o,snapshot,authorized,access});if(typeof window!=='undefined'&&typeof window.renderVirtualCockpit==='function')window.renderVirtualCockpit({status,observation:o,snapshot,authorized,access,lock:access.lock,latestField,fieldMeta,climateState,climateDetail:$('climateDetail').textContent});$('snapshotMeta').hidden=!snapshot;text('partial',snapshot?`${snapshot.complete?'完整回報':'部分回報'}${snapshot.errors?.length?' · '+snapshot.errors.length+' 個未回報或錯誤項目':''}。資料時間以各欄車端回報為準。`:'');
 const phases={idle:'露營模式待機',preflight:'準備露營模式',camper_initial_wake_recheck:'近期已喚醒，重新讀取車況',camper_initial_wake:'喚醒車輛確認空調',camper_initial_start:'送出空調啟動指令',wait_start:'等待車端 ON 確認',wait_refresh:'等待車端更新',running:'露營模式運作中',waiting_expiry:'等待本輪到期',renewing:'接續空調',camper_manual_read:'手動讀取車況',camper_manual_restart:'手動重啟空調',camper_round_update:'更新本輪空調時間',camper_renew_stop:'空調續接：等待車端 OFF',camper_renew_start:'空調續接：等待車端 ON',stopping:'停止中',wait_final_stop:'等待車端 OFF 確認',error:'操作異常',unconfirmed:'指令結果未確認',read:'讀取車況中',refresh:'喚醒車輛中',start:'空調啟動中',stop:'空調停止中',lock:'模擬上鎖中',unlock:'模擬解鎖中'};
 text('phase',phases[c.phase]||c.phase);text('cycles',c.cycles);text('remaining',c.active?minutes(c.remainingSeconds):'—');text('roundRemaining',c.active?minutes(c.roundRemainingSeconds):'—');text('next',c.nextCheckAt?new Date(c.nextCheckAt).toLocaleTimeString('zh-TW',{hour12:false,timeZone:'Asia/Taipei'}):'—');text('reason',msg(c.reason));text('finalOff',c.active?'露營執行中':c.stopConfirmed?'已確認 OFF':c.cleanupError?msg(c.cleanupError):'尚未確認');
 if(c.sessionId&&lastSession!==c.sessionId){lastSession=c.sessionId;$('hours').value=c.totalMinutes/60;$('protect').checked=c.minBatteryPercent!==null;$('threshold').value=c.minBatteryPercent??30;}
 text('currentSettings',c.active?`目前設定：${Number((c.totalMinutes/60).toFixed(3))} 小時；${c.minBatteryPercent===null?'未啟用電量保護':'停止電量 '+c.minBatteryPercent+'%'}。`:'目前無執行中的露營會話。');
 $('threshold').disabled=!$('protect').checked;
 const blocked=waiting||manualClimatePending||status.busy||!!v751CampTrack?.pending||!status.vehicleConfigured||!authorized;
 const camperReadAllowed=!!(status.camperActionsAvailable&&c.active&&!waiting&&!manualClimatePending&&!operation&&!v751CampTrack?.pending&&status.vehicleConfigured&&authorized);
 $('quick-read').disabled=hasReadTracking()?false:!!operation||blocked&&!camperReadAllowed;$('quick-refresh').disabled=blocked||!status.controlsEnabled;// V7.3.8: a live session with a verified mapping may request a fresh preflight, not bypass the parked gate.
 const climateStamp=Date.parse(o?.capturedAt??'');
 const canAdopt=authorized&&o?.state==='on'&&o?.driveState!=='on'&&Number.isFinite(climateStamp)&&climateStamp<=Date.now()&&Date.now()-climateStamp<=180000&&typeof o.remainingMinutes==='number'&&Number.isFinite(o.remainingMinutes)&&o.remainingMinutes*60000>Date.now()-climateStamp;
 const canCheckDrive=!canAdopt&&!sim&&status.driveMappingConfigured===true&&drive.state==='unknown'&&o?.driveState!=='on';
 const campBlock=!status.vehicleConfigured?'尚未設定 VIN':!authorized?'尚未登入或授權已失效':!status.controlsEnabled?'實車控制已停用（唯讀模式）':status.recoveryRequired&&!c.active?'前次空調結果未確認，請先確認關閉':blocked&&!c.active?'車輛有其他操作進行中':o?.driveState==='on'?'車輛運作中或最後行車回報為開啟，請確認停妥並更新車況':drive.state!=='off'&&!canCheckDrive&&!canAdopt?(!sim&&!status.driveMappingConfigured?'尚未設定經實車驗證的 DriveStatus 欄位；請讀取車況並查看 API 診斷中的行車狀態候選欄位。':drive.reason):'';
 const campHint=c.active?'露營會話處理中；實際運作請以車端確認及下方狀態為準。':campBlock||(canAdopt?'已確認遠端空調開啟；可直接接管，不重送啟動指令。請確認車輛已停妥，並保持有人監督。':canCheckDrive?'車端行車狀態較舊或未回報；啟動前將重新讀取，必要時喚醒一次，確認已熄火後才會送出空調指令。':'已確認車輛熄火；每次啟動及接續前將再次確認。');
 text('campDriveHint',campHint);$('campDriveHint').dataset.tone=campBlock?'blocked':canCheckDrive&&!c.active?'check':'ready';
 $('camperStart').disabled=!!v751CampPermission()||c.active;$('camperStart').textContent=canAdopt?'啟用露營模式':canCheckDrive?'檢查並啟動露營':'啟動露營模式';$('camperStart').title=campHint;
 $('campReadStatus').disabled=$('quick-read').disabled;$('campWakeStatus').disabled=$('quick-refresh').disabled;
 $('campRecoveryHint').hidden=$('campRecoveryLink').hidden=!(status.recoveryRequired&&!c.active);syncClimateAction(o,authorized);$('camperStop').disabled=waiting||!c.active||!status.controlsEnabled;$('camperStop').hidden=!c.active;$('camperUpdate').disabled=waiting||!c.active||!status.controlsEnabled;$('camperStart').hidden=c.active;$('camperUpdate').hidden=!c.active;
 const campQuick=$('vcQuickCamp');campQuick.disabled=false;const campLabel=c.active?'露營模式運作中':'智慧露營 3.0';text('vcQuickCampLabel',campLabel);campQuick.setAttribute('aria-label',campLabel);campQuick.title='開啟智慧露營設定';campQuick.setAttribute('aria-pressed',String(!!c.active));
 syncQuickActions();v751RenderCamp();
 renderClimateProgress();
 if(typeof window!=='undefined')window.renderV70Extras?.();
 if(typeof window!=='undefined')window.renderRemoteAccess?.();
 if(typeof window!=='undefined')window.renderBatteryHealth?.();
 $('saveVin').disabled=waiting||status.busy||status.vehicleConfigured;$('reset').disabled=waiting||status.busy;$('finishLogin').disabled=waiting||status.busy;$('login').setAttribute('aria-disabled',String(waiting||status.busy||!status.vehicleConfigured));
 accountView();
 text('opInfo',status.busy?'服務正在處理操作。':'');
}
let updatePromise=null;
// One automatic cloud read per page load / newly authenticated live session.
// Wait until the coordinator is available; do not retry repeatedly on failure.
let autoReadReady=false,autoReadPending=false,autoReadStatusFresh=false;
function maybeAutoRead(){
 if(!accountReady()){autoReadReady=false;autoReadPending=false;return;}
 if(!autoReadReady){autoReadReady=true;autoReadPending=true;}
 if(!autoReadPending)return;
 if(hasReadTracking()){autoReadPending=false;return;}
 if(waiting||status.busy||status.camper?.active||v751CampTrack?.pending||operation||manualClimatePending||climateDialogPending||document.querySelector('dialog[open]'))return;
 autoReadPending=false;
 void readVehicle();
}
function update(){if(updatePromise)return updatePromise;autoReadStatusFresh=false;updatePromise=refreshStatus().finally(()=>{updatePromise=null;if(autoReadStatusFresh)maybeAutoRead();});return updatePromise;}
function applyStatusResponse(s){csrf=s.csrf;status=s.status;snapshot=s.snapshot;authState=s.auth;accessDemoConfigured=s.accessDemoConfigured===true;accessPinConfigured=s.accessPinConfigured===true;if(!v772TokenReady())v772PinAcceptedSession=false;else if(accessPinConfigured)v772PinAcceptedSession=true;if(!authState.hasTokens||authState.blocked||status.mode!=='live'||!status.vehicleConfigured)clearParking();mapsEmbedKey=typeof s.mapsEmbedKey==='string'?s.mapsEmbedKey:'';}
async function refreshStatus(){loading=true;try{applyStatusResponse(await api('/api/status'));autoReadStatusFresh=true;render();if(firstStatus){firstStatus=false;showMessage(status.mode==='simulation'?'離線模擬已就緒。':authState.hasTokens&&!authState.blocked?'':authState.blocked?'Audi 授權不可用，請重新登入。':'請在帳號與授權區完成 VIN 設定及 Audi 登入。');}if(operation){try{const op=await api('/api/operations/'+encodeURIComponent(operation));if(['succeeded','failed','outcome_unknown'].includes(op.state)){if((climateProgress?.active&&op.id===climateProgress.id)||(['restart','flash'].includes(v742Action?.kind)&&op.id===v742Action.id)){try{applyStatusResponse(await api('/api/status',undefined,10000));}catch{if(climateProgress?.id===op.id)climateProgress.finalStatusUnavailable=true;if(v742Action?.kind==='restart'&&v742Action.id===op.id)v742Action.finalStatusUnavailable=true;}}showMessage(op.state==='succeeded'?(climateNoopMessage(op.result)|| (op.command==='temperature'?'空調設定已獲車端確認。':(['lock','unlock'].includes(op.command)?(status.mode==='simulation'?'離線模擬門鎖操作完成。':'門鎖已獲車端確認。'):'操作完成，請查看車端確認狀態。'))):op.state==='outcome_unknown'?'指令結果尚未確認，不代表執行失敗。'+(op.error?msg(op.error):'請讀取車況或查看 myAudi。'):msg(op.error||op.state));finishClimateProgress(op);window.climateSettingsCompleted?.(op);v742Finish(op);operation=null;quickInitiated=false;manualClimatePending=false;render();}}catch(e){showMessage('尚未查到操作結果，請勿重送。操作 ID：'+operation);}}}catch(e){showMessage('無法讀取本機服務：'+e.message);}finally{loading=false;}}
function newId(){if(globalThis.crypto?.randomUUID)return crypto.randomUUID().replaceAll('-','');return Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');}
async function command(path,extra={}){if(path==='/api/vehicle/read')return readVehicle();if(waiting||(manualClimatePending&&operation))return;waiting=true;render();const requestId=climateProgress?.active&&path==='/api/vehicle/'+climateProgress.action?climateProgress.id:newId();if(v742Action&&path==='/api/vehicle/'+v742Action.kind)v742Action.id=requestId;window.climateSettingsSubmitted?.(requestId,extra,path);try{const op=await api(path,{requestId,...extra},15000);if(op.id!==requestId)throw new Error('operation_mismatch');operation=op.id;if(climateProgress?.id===requestId){climateProgress.accepted=true;renderClimateProgress();}showMessage('已接單，等待服務及車端確認：'+op.id.slice(0,8));}catch(e){if([400,401,403,409,415,422].includes(e.httpStatus)){showMessage(msg(e.message));quickInitiated=false;operation=null;manualClimatePending=false;finishClimateProgress({id:requestId,state:'failed',error:e.message});window.climateSettingsCompleted?.({id:requestId,state:'failed',error:e.message});v742Finish({id:requestId,state:"failed",error:e.message,command:path.split("/").pop()});}else{showMessage(msg(e.message)+'；若連線中斷，請先查詢原操作，不要重送。請求 ID：'+requestId);operation=requestId;if(climateProgress?.id===requestId)climateProgress.receiptUnknown=true;}}finally{waiting=false;await update();render();}}
// Read progress is tied to its own durable operation ID, never to an unrelated command.
let readTracking=null,readCloseTimer=null,readCloseAt=null;
function cancelReadAutoClose(){if(readCloseTimer!==null)clearTimeout(readCloseTimer);readCloseTimer=null;readCloseAt=null;}
function renderReadCloseCountdown(){if(readTracking?.phase==='success')text('readProgressDone','完成');}
function scheduleReadAutoClose(t){
 cancelReadAutoClose();
 if(readTracking!==t||t.phase!=='success'||!$('readProgress').open)return;
 readCloseAt=Date.now()+3000;
 readCloseTimer=setTimeout(()=>{
  if(readTracking!==t||t.phase!=='success')return;
  closeReadProgress();
 },3000);
 renderReadCloseCountdown();
}
const hasReadTracking=()=>!!readTracking&&['submitting','running','checking','uncertain'].includes(readTracking.phase);
const readTerminal=()=>!!readTracking&&['success','partial','failed','unknown'].includes(readTracking.phase);
function renderReadProgress(){
 const t=readTracking;if(!t)return;
 const elapsed=Math.max(0,Math.floor(((t.finished??Date.now())-t.started)/1000));
 text('readProgressElapsed',elapsed+' 秒');text('readProgressId',t.id);text('readProgressNote',status?.mode==='simulation'?'離線模擬，不連線 Audi 或操作實車。':'僅讀取 Audi 最近收到的車況，不會主動喚醒車輛或啟動空調。');
 text('readProgressState',t.title);text('readProgressDetail',t.detail);
 const icon=$('readProgressIcon'),finished=readTerminal(),uncertain=t.phase==='uncertain';
 const kind=finished?(t.phase==='partial'?'unknown':t.phase):uncertain?'unknown':'pending';icon.setAttribute('data-state',kind);icon.textContent=kind==='success'?'✓':kind==='failed'?'!':kind==='unknown'?'?':'';
 $('readProgressBar').hidden=finished||uncertain;
 text('readProgressClose',finished||uncertain?'關閉':'背景繼續');text('readProgressDone',t.phase==='success'?'完成':finished||uncertain?'關閉':'背景繼續');
 renderReadCloseCountdown();
 $('readProgressRetry').hidden=!uncertain;$('readProgressForget').hidden=!uncertain;
}
function setReadPhase(t,phase,title,detail){if(readTracking!==t)return;t.phase=phase;t.title=title;t.detail=detail;if(readTerminal())t.finished=Date.now();renderReadProgress();}
function openReadProgress(){if(!$('readProgress').open)$('readProgress').showModal();renderReadProgress();}
function closeReadProgress(){cancelReadAutoClose();if($('readProgress').open)$('readProgress').close();render();}
function finishRead(t,phase,title,detail){if(readTracking!==t)return;setReadPhase(t,phase,title,detail);showMessage(phase==='success'?'車況讀取完成':'車況未完成讀取');if(phase==='success')scheduleReadAutoClose(t);else cancelReadAutoClose();render();}
// Read success means that a newly saved snapshot contains valid core vehicle data.
// Keep snapshot.complete/errors unchanged: they describe all queried jobs, not core availability.
// Old cloud data may be read successfully; freshness and command safety are evaluated separately.
function assessCoreRead(s,sim=false){
 const fields=Array.isArray(s?.fields)?s.fields:[],missing=[];
 const valid=(rows,test)=>{
  if(!rows.length)return false;
  const stamp=f=>{const t=Date.parse(f.capturedAt);return Number.isFinite(t)?t:-Infinity;};
  const newest=Math.max(...rows.map(stamp));const latest=rows.filter(f=>stamp(f)===newest);
  return latest.every(f=>f.quality==='ok'&&test(f))&&new Set(latest.map(f=>JSON.stringify([f.display,f.number??null]))).size===1;
 };
 const field=(id,test)=>valid(fields.filter(f=>f.id===id),test);
 const number=(min,max)=>f=>Number.isFinite(f.number)&&f.number>=min&&f.number<=max;
 const o=s?.observation;
 if(!field('battery',number(0,100))||!Number.isFinite(o?.battery)||o.battery<0||o.battery>100)missing.push('高壓電池電量');
 if(!field('range',number(0,Infinity)))missing.push('預估續航');
 if(!field('door_lock',f=>['已上鎖','未上鎖'].includes(f.display)))missing.push('中央門鎖');
 if(!sim){
  const doorOK=f=>{const values=String(f.display??'').split('、');return values.every(v=>['已關閉','未關閉','已上鎖','未上鎖'].includes(v))&&values.includes('已關閉')!==values.includes('未關閉')&&!(values.includes('已上鎖')&&values.includes('未上鎖'));};
  for(const part of ['frontLeft','frontRight','rearLeft','rearRight'])if(!valid(fields.filter(f=>accessMatches(f,part,['doors'])),doorOK))missing.push(accessParts[part]+'車門');
 }
 if(!field('climate',f=>['運作中','已關閉','加熱中','冷卻中','通風中'].includes(f.display))||!['on','off'].includes(o?.state))missing.push('遠端空調');
 if((s?.errors??[]).some(e=>typeof e==='string'&&e.startsWith('selectivestatus:')))missing.push('主要車況 API');
 return {ok:missing.length===0,missing};
}
async function checkReadProgress(){
 const t=readTracking;if(!t||t.polling||!['running','checking'].includes(t.phase))return;
 if(Date.now()-t.checkFrom>=120000){setReadPhase(t,'uncertain','尚未確認讀取結果','已暫停自動查詢。可繼續查詢原操作，或結束追蹤；不會自動重送。');render();return;}
 t.polling=true;
 try{
  const op=await api('/api/operations/'+encodeURIComponent(t.id),undefined,10000);
  if(readTracking!==t)return;
  if(op.id&&op.id!==t.id||op.command&&op.command!=='read')throw new Error('operation_mismatch');
  if(op.state==='succeeded'){
   setReadPhase(t,'checking','正在確認讀取結果','後端已完成讀取，正在更新儀表板。');
   // A poll may have started just before the operation completed; refresh once more if needed.
   await update();if(op.createdAt&&(!snapshot?.savedAt||Date.parse(snapshot.savedAt)<Date.parse(op.createdAt)))await update();
   if(readTracking===t&&snapshot?.savedAt&&op.createdAt&&Date.parse(snapshot.savedAt)>=Date.parse(op.createdAt)){
    const authorized=status?.mode==='simulation'||accountReady();
    const core=assessCoreRead(snapshot,status?.mode==='simulation');
    const ok=authorized&&core.ok;
    const extra=snapshot.errors?.length??0;
    const detail=!authorized?'授權狀態已變更，請重新登入後讀取。':ok?('必要車況已保存，請查看各欄位回報時間。'+(extra?' 另有 '+extra+' 個未回報或錯誤項目，詳見資料回報明細及 API 資料探索。':'')):('已保存部分車況；必要資料未取得或無法判讀：'+core.missing.join('、')+'。');
    finishRead(t,ok?'success':'partial',ok?'車況讀取完成':'車況未完成讀取',detail);
   }else if(readTracking===t){finishRead(t,'unknown','車況未完成讀取','後端已完成讀取，但尚未確認新快照已顯示。請查看上次查詢時間。');}
  }else if(op.state==='failed')finishRead(t,'failed','車況未完成讀取',msg(op.error||'operation_failed')+'。');
  else if(op.state==='outcome_unknown')finishRead(t,'unknown','車況未完成讀取','服務未保存最終結果，請查看上次查詢時間，再決定是否重新讀取。');
  else if(op.state==='running'||op.state==='accepted')setReadPhase(t,'running','正在讀取車況',status?.mode==='simulation'?'模擬服務已接單，正在整理車況資料。':'Audi 讀取請求已接單，正在等待資料並整理車況。');
  else setReadPhase(t,'checking','正在確認讀取結果','服務尚未提供可辨識的結果，會繼續查詢原操作。');
 }catch(e){if(readTracking===t&&!readTerminal())setReadPhase(t,'checking','正在確認讀取結果','暫時無法取得操作狀態，將繼續查詢原操作，不會重複送出。');}
 finally{t.polling=false;}
}
async function readVehicle(){
 if(hasReadTracking()){openReadProgress();return;}
 if(waiting||!status||operation||manualClimatePending||v751CampTrack?.pending||status.busy&&!status.camperActionsAvailable||!status.vehicleConfigured||!(status.mode==='simulation'||accountReady()))return;
 cancelReadAutoClose();
 const t={id:newId(),started:Date.now(),checkFrom:Date.now(),phase:'submitting',title:'準備讀取車況',detail:'正在送出讀取請求。',polling:false};readTracking=t;waiting=true;showMessage('正在送出讀取車況請求…');render();openReadProgress();
 try{
  const op=await api('/api/vehicle/read',{requestId:t.id},15000);
  if(op.id!==t.id)throw new Error('operation_mismatch');
  setReadPhase(t,'running','正在讀取車況','服務已接單，正在確認操作結果。');showMessage('正在讀取車況，可查看讀取進度。');
 }catch(e){
  if([400,401,403,409,415,422].includes(e.httpStatus))finishRead(t,'failed','車況未完成讀取',msg(e.message)+'。');
  else {setReadPhase(t,'checking','正在確認讀取結果','未收到接單回應，將使用原請求編號查詢，不會重送。');showMessage('正在確認原操作結果，請勿重送。');}
 }finally{waiting=false;render();}
 if(!readTerminal())await checkReadProgress();else await update();
}
$('readProgressClose').onclick=closeReadProgress;$('readProgressDone').onclick=closeReadProgress;
$('readProgress').addEventListener('close',()=>{if(!$('readProgress').open)cancelReadAutoClose();render();});
$('readProgressRetry').onclick=()=>{const t=readTracking;if(t?.phase!=='uncertain')return;t.checkFrom=Date.now();setReadPhase(t,'checking','正在確認讀取結果','繼續查詢原操作，不會重送讀取請求。');void checkReadProgress();};
$('readProgressForget').onclick=()=>{if(readTracking?.phase!=='uncertain')return;if(!confirm('確定結束追蹤？這不會取消後端操作。'))return;readTracking=null;closeReadProgress();};

function settings(){const h=Number($('hours').value),b=$('protect').checked?Number($('threshold').value):null;if(!$('hours').value||!Number.isFinite(h)||h<1/60||h>24||b!==null&&(!$('threshold').value||!Number.isFinite(b)||b<0||b>100))throw new Error('invalid_settings');return {totalMinutes:Math.min(1440,Math.max(1,h*60)),minBatteryPercent:b};}
function camperCommand(action){try{const extra=action==='stop'?{}:settings();if(action==='update')extra.sessionId=status.camper.sessionId;if(action==='start'){const cap=$('scCapacity').valueAsNumber,power=$('scLoad').valueAsNumber;if(!Number.isFinite(cap)||cap<1||cap>200||!Number.isFinite(power)||power<.1||power>20)throw new Error('invalid_settings');extra.capacityKwh=cap;extra.powerKw=power;extra.confirmedParked=true;}if(action==='start')return v751StartCamp(extra,false);return command('/api/camper/'+action,extra);}catch(e){showMessage(msg(e.message));}}
async function account(path,body,clear){if(waiting||!status)return;waiting=true;text('accountMessage','');render();try{await api(path,body);if(clear)$(clear).value='';if(path==='/api/vehicle/reset')resetVinDisplay();if(path==='/api/account/logout'){previousAccountState=null;showMessage('');text('accountMessage','');}else{showMessage('設定完成');text('accountMessage',path==='/api/vehicle/configure'?'車輛已儲存，請按「登入 Audi」。':'設定完成');}}catch(e){const message=msg(e.message);showMessage(message);text('accountMessage',message);}finally{if(updatePromise)await updatePromise;waiting=false;await update();render();}}
$('accountAction').onclick=()=>{if(!status||waiting)return;$('accountMenu').open=false;if(accountReady()){if(status.busy||status.camper.active)return;v764ShowLogout();}else{openAccount();}};
$('accountClose').onclick=()=>{if(accountReady()||status?.mode==='simulation')closeAccount();};
$('account').addEventListener('cancel',e=>{if(status?.mode==='live'&&!accountReady())e.preventDefault();});
$('v769AccountSettings').onclick=()=>{if(!accountReady()||waiting||status.busy||status.camper.active)return;$('accountMenu').open=false;v769ManualAccount=true;openAccount();};
$('v769PinOpen').onclick=()=>{if(!$('v769PinOpen').disabled)$('v714PinSettingsOpen').click();};
function v769VinControls(){const vin=$('v769Vin').value.trim().toUpperCase();$('v769VinSave').disabled=v769VinBusy||!$('v769VinConfirm').checked||!/^[A-HJ-NPR-Z0-9]{17}$/.test(vin);$('v769Vin').disabled=$('v769VinConfirm').disabled=$('v769VinClose').disabled=v769VinBusy;}
$('v769ChangeVin').onclick=()=>{if($('v769ChangeVin').disabled||!status?.vehicleConfigured)return;$('v769Vin').value=vinLoadState==='loaded'?$('vin').value:'';$('v769VinConfirm').checked=false;text('v769VinMessage','');v769VinControls();$('v769VinDialog').showModal();};
$('v769Vin').oninput=v769VinControls;$('v769VinConfirm').onchange=v769VinControls;
$('v769VinClose').onclick=()=>{if(!v769VinBusy)$('v769VinDialog').close();};
$('v769VinDialog').addEventListener('cancel',e=>{if(v769VinBusy)e.preventDefault();});
$('v769VinDialog').addEventListener('close',()=>{$('v769Vin').value='';$('v769VinConfirm').checked=false;text('v769VinMessage','');});
$('v769VinSave').onclick=async()=>{if($('v769VinSave').disabled||waiting||!status||status.busy||status.camper.active||status.recoveryRequired)return;const vin=$('v769Vin').value.trim().toUpperCase();v769VinBusy=true;waiting=true;v769VinControls();text('v769VinMessage','正在儲存車輛設定……');try{const result=await api('/api/vehicle/change',{vin,confirmed:true});if(result.changed===true){$('v769Vin').value='';location.reload();return;}if(result.changed!==false)throw new Error('operation_failed');text('v769VinMessage','VIN 未變更，原有資料已保留。');}catch(e){text('v769VinMessage',msg(e.message));}finally{v769VinBusy=false;waiting=false;v769VinControls();await update();}};
// Native details menu; close on outside click or Escape without changing authorization.
if(document.addEventListener){document.addEventListener('click',e=>{const menu=$('accountMenu');if(menu.open&&!menu.contains(e.target))menu.open=false;});document.addEventListener('keydown',e=>{const menu=$('accountMenu');if(e.key==='Escape'&&menu.open){menu.open=false;menu.querySelector('summary')?.focus();}});}
$('account').addEventListener('close',()=>{if(!$('account').open){v769ManualAccount=false;resetVinDisplay();}});
$('retryVin').onclick=()=>{if(vinLoadState==='error')void loadSavedVin();};

$('vin').addEventListener('input',()=>{v772VinEdited=true;});
$('login').addEventListener('click',e=>{e.preventDefault();if(e.currentTarget.getAttribute('aria-disabled')!=='true')void v772BeginLogin();});
async function v772BeginLogin(){
 if(v772LoginBusy||waiting||!status||status.busy||v772TokenReady())return;
 const vin=$('vin').value.trim().toUpperCase();if(!/^[A-HJ-NPR-Z0-9]{17}$/.test(vin)){text('accountMessage',msg('invalid_vehicle_id'));return;}
 v772LoginBusy=true;waiting=true;render();text('accountMessage','正在準備 Audi 登入……');
 try{
  if(status.vehicleConfigured){const saved=await api('/api/vehicle/identity',{});if(saved.vin!==vin){if(!confirm('更換 VIN 將清除舊車的本機授權與歷史紀錄。確認已備份並繼續？')){text('accountMessage','已取消更換 VIN。');return;}const changed=await api('/api/vehicle/change',{vin,confirmed:true});if(changed.vehicleConfigured!==true)throw new Error('operation_failed');}}
  else{const saved=await api('/api/vehicle/configure',{vin});if(saved.vehicleConfigured!==true)throw new Error('operation_failed');}
  if(updatePromise)await updatePromise;await update();
  window.audiSelectTheme?.('rssport');
  if(location.hostname!=='localhost'){text('accountMessage','首次登入 Audi 需在電腦本機以 http://localhost:8080 開啟完成授權；完成後即可直接在手機上使用。');return;}
  text('accountMessage','正在前往 Audi 官方登入……');
  location.assign('/audi/start');
 }catch(e){text('accountMessage',msg(e.message));}
 finally{v772LoginBusy=false;waiting=false;render();}
}
function v772PinControls(){const valid=/^[0-9]{4}$/.test($('v772PinInput').value);$('v772PinSave').disabled=v772PinBusy||waiting||!v772TokenReady()||!!status?.busy||!valid||!$('v772PinConsent').checked;$('v772PinInput').disabled=$('v772PinConsent').disabled=v772PinBusy;$('v772PinCancel').disabled=v772PinBusy||waiting||!!status?.busy;}
$('v772PinInput').oninput=v772PinControls;$('v772PinConsent').onchange=v772PinControls;
$('v772PinDialog').addEventListener('cancel',e=>e.preventDefault());
$('v772PinCancel').onclick=()=>{if(!$('v772PinCancel').disabled){$('v772PinInput').value='';v772PinControls();v764ShowLogout();}};
$('v772PinSave').onclick=async()=>{
 if($('v772PinSave').disabled)return;
 const body={pin:$('v772PinInput').value,confirmed:true};$('v772PinInput').value='';v772PinBusy=true;waiting=true;v772PinControls();text('v772PinMessage','正在加密儲存 S-PIN……');
 try{const result=await api('/api/access-settings/save',body);if(result.configured!==true)throw new Error('operation_failed');text('v772PinMessage','設定完成，正在確認授權……');if(updatePromise)await updatePromise;await update();if(!accessPinConfigured)text('v772PinMessage','尚未確認 S-PIN 儲存，請重新設定。');}
 catch(e){text('v772PinMessage',msg(e.message));}
 finally{delete body.pin;v772PinBusy=false;waiting=false;v772PinControls();render();}
};
// Single control surface: the floating rail owns permissions, labels and command handlers.
const quickCommands=['read','refresh'];
// V6.7: both the climate card and shortcut use the same reported state.
function reportedClimateState(o,authorized){return authorized&&['on','off'].includes(o?.state)?o.state:'unknown';}
function climateActionModel(o,authorized,explicitAction){
 const c=status.camper,state=reportedClimateState(o,authorized);
 const stamp=Date.parse(o?.capturedAt??'');const stale=!Number.isFinite(stamp)||Date.now()-stamp>180000||stamp>Date.now();
 const drive=driveModel(o,authorized);
 const action=explicitAction==='stop'||(!explicitAction&&c.active)?'stop':explicitAction==='start'?(drive.state==='on'?'blocked':status.mode==='simulation'&&drive.state!=='off'?'read':'start'):state==='on'?'stop':state==='off'?(drive.state==='on'?'blocked':status.mode==='simulation'&&drive.state!=='off'?'read':'start'):'refresh';
 const processing=manualClimatePending||waiting||!!operation||(!c.active&&!!v751CampTrack?.pending)||hasReadTracking()||status.busy&&!c.active&&['start','wait_start','stop','stopping','wait_final_stop','refresh','wait_refresh'].includes(c.phase);
 const label=explicitAction==='stop'||(!explicitAction&&c.active)?'關閉空調':explicitAction==='start'?'開啟空調':state==='on'?'關閉空調':state==='off'?'開啟空調':'確認空調狀態';
 // V6.8: recovery protects automatic camping, not an explicit one-shot manual START.
 const recoveryWarning=action==='start'&&status.recoveryRequired&&!c.active?'前次空調指令尚未確認；請先查看 myAudi 確認車況。仍可手動開啟空調，送出前會再次詢問。':'';
 const camperBlocked=c.active&&action!=='stop';
 const reason=processing?'等待原廠及車端確認，請勿重複操作':!status.controlsEnabled?'實車控制已停用（唯讀模式）':!status.vehicleConfigured?'尚未設定 VIN':!authorized?'尚未登入或需重新授權':status.busy&&!(c.active&&action==='stop')?'車輛有其他操作進行中':camperBlocked?'露營模式運作中；請使用露營停止功能':action==='blocked'?drive.reason:'';
 return {state,action,label,reason,stale,drive,processing,recoveryWarning};
}
// V7.7.6: common presentation gate for both climate panels; no change to cloud command API.
function climateSettingsBlocked(o=status?.observation??snapshot?.observation,authorized=status?.mode==='simulation'||accountReady()){
 if(!status||!authorized||!status.vehicleConfigured)return '請先完成 Audi 授權及車輛設定';
 if(!status.controlsEnabled)return '實車控制尚未啟用';
 if(status.camper?.active)return '智慧露營運作中，請先停止露營';
 if(waiting||operation||manualClimatePending||climateDialogPending||status.busy||hasReadTracking()||v751CampTrack?.pending)return '空調或其他操作進行中，請稍候';
 if(reportedClimateState(o,authorized)!=='off')return reportedClimateState(o,authorized)==='on'?'請先關閉空調再設定':'空調狀態未知，請先讀取車況';
 if(driveModel(o,authorized).state==='on')return '車輛運作中，請先熄火';
 return '';
}
// V7.7.7: shared visibility for both normal climate control surfaces.
function climatePanelVisibility(o=status?.observation??snapshot?.observation,authorized=status?.mode==='simulation'||accountReady()){
 const state=reportedClimateState(o,authorized);
 return {state,start:state!=='on',settings:state!=='on',stop:state==='on'};
}
function syncClimateAction(o,authorized){
 const b=$('quick-climate'),m=climateActionModel(o,authorized),view=climatePanelVisibility(o,authorized);b.dataset.state=m.state;b.dataset.action=m.action;b.dataset.pending=String(m.processing);b.setAttribute('aria-busy',String(m.processing));b.disabled=!!m.reason;text('quick-label-climate',m.label);b.setAttribute('aria-label',m.label);b.setAttribute('aria-pressed',String(m.state==='on'));b.setAttribute('title',m.reason||m.recoveryWarning|| (m.action==='read'?m.drive.reason:m.action==='start'&&m.drive.state==='unknown'?'車輛啟動狀態未確認；由 Audi 原廠驗證是否可開啟空調':m.stale?'車端回報較舊；由 Audi 原廠驗證':m.label));
 for(const [id,action] of [['v706Climate','start'],['v706ClimateStop','stop'],['v70Climate','start'],['v70ClimateStop','stop']]){
  const dest=$(id);if(!dest)continue;const model=climateActionModel(o,authorized,action),visible=view[action],stateBlocked=action==='start'?view.state!=='off':view.state!=='on';
  dest.hidden=!visible;dest.disabled=!visible||stateBlocked||!!model.reason||climateDialogPending;
  dest.dataset.action=action;dest.dataset.state=view.state;dest.dataset.pending=String(model.processing||climateDialogPending);dest.setAttribute('aria-busy',String(model.processing||climateDialogPending));dest.setAttribute('aria-label',model.label);dest.title=model.label+(model.reason?' · '+model.reason:stateBlocked?' · 空調狀態未知，請先讀取車況':model.recoveryWarning?' · '+model.recoveryWarning:'');
 }
 const settings=$('v776CockpitSettings'),reason=climateSettingsBlocked(o,authorized);
 if(settings){settings.hidden=!view.settings;settings.disabled=!view.settings||!!reason;settings.title='傳送設定'+(reason?' · '+reason:'');}
 const heading=$('v706CockpitClimate').querySelector('.v706-climate-heading');heading.disabled=!!reason;
 // Separate explicit recovery; never show normal STOP on an OFF report.
 const recovery=$('climateRecoveryStop'),hint=$('climateShortcutHint');
 if(recovery){recovery.hidden=!(authorized&&status.vehicleConfigured&&status.controlsEnabled&&status.recoveryRequired&&!status.camper.active&&m.state!=='on');recovery.disabled=waiting||status.busy||manualClimatePending||!!operation||climateDialogPending||hasReadTracking();}
 if(hint){const note=m.reason||m.recoveryWarning;hint.hidden=!note;text('climateShortcutHint',note);}
} 
function confirmClimate(title,body,action){
 const d=$('climateConfirmModal');if(d.open||climateDialogPending)return Promise.resolve(false);
 climateDialogPending=true;text('climateConfirmTitle',title);text('climateConfirmBody',body);d.dataset.action=action;
 const f=getField('climate_target'),showTemp=action==='start';$('climateConfirmTemp').hidden=!showTemp;
 text('climateConfirmTempValue',f?.quality==='ok'?f.display:'—');text('climateConfirmTempMeta',f?.quality==='ok'?(f.capturedAt?date(f.capturedAt)+' · '+age(f.capturedAt):'時間未知'):'尚無車端回報');
 text('climateConfirmSubmit',action==='start'?'開啟空調':action==='stop'?'關閉空調':action==='temperature'?'套用溫度':'喚醒車輛');render();
 return new Promise(resolve=>{d.returnValue='';const close=()=>{climateDialogPending=false;render();resolve(d.returnValue==='confirm');};d.addEventListener('close',close,{once:true});$('climateConfirmSubmit').onclick=()=>d.close('confirm');$('climateConfirmCancel').onclick=$('climateConfirmClose').onclick=()=>d.close('cancel');try{d.showModal();}catch{d.removeEventListener('close',close);climateDialogPending=false;resolve(false);}});
}
async function toggleClimate(explicitAction){
 if(!status||climateDialogPending||(!explicitAction&&$('quick-climate').disabled))return;
 const authorized=status.mode==='simulation'||accountReady();const m=climateActionModel(status.observation??snapshot?.observation,authorized,explicitAction);if(m.reason||(explicitAction==='start'&&m.state!=='off')||(explicitAction==='stop'&&m.state!=='on'))return;
 if(m.action==='read'){closeQuickMenu();showMessage(m.drive.reason+'；先讀取車況，不會開啟空調。');return command('/api/vehicle/read');}
 const active=!!status.camper.active,uncertain=status.climateCommand?.result==='vehicle_unconfirmed';
 const target=m.action==='start'?window.selectedClimateTarget?.():undefined;
 let title='',body='';
 if(m.action==='start'&&m.recoveryWarning){title='確認開啟空調';body=m.recoveryWarning?'前次空調指令尚未確認。請先確認 myAudi 車況及車輛已熄火。確定要送出一次開啟空調指令？':'將送出一次遠端空調啟動指令，使用現有後端設定；請確認車輛已熄火。';}
 if(m.action==='start'&&Number.isFinite(target))body+=' 先讀取空調狀態，若尚未開啟，再確認目標溫度 '+target.toFixed(1)+'°C，若不同則先寫入，確認成功才開啟空調。';
 if(m.action==='refresh'){title='確認喚醒車輛';body='空調狀態未知，是否喚醒車輛確認？不會直接開啟空調。';}
 if(m.action==='stop'&&active){title='確認關閉空調';body='關閉空調將停止露營模式，確定執行？';}
 if(m.action==='stop'&&!active&&uncertain){title='確認關閉空調';body='前次指令尚未確認。建議先讀取車況或查看 myAudi；確定仍要重新送出關閉指令？';}
 if(title&&!await confirmClimate(title,body,m.action))return;
 // Revalidate after the modal: polling may have changed permissions or vehicle state.
 const latest=climateActionModel(status.observation??snapshot?.observation,status.mode==='simulation'||accountReady(),explicitAction);
 if(latest.reason||(explicitAction==='start'&&latest.state!=='off')||(explicitAction==='stop'&&latest.state!=='on')||latest.action!==m.action||latest.recoveryWarning!==m.recoveryWarning||active!==!!status.camper.active||uncertain!==(status.climateCommand?.result==='vehicle_unconfirmed')){showMessage('車況或操作條件已更新，請重新確認。');return;}
 quickInitiated=true;clearTimeout(quickFeedbackTimer);$('quickFeedback').hidden=true;closeQuickMenu();showMessage('正在讀取車況並確認操作條件…');
 if(['start','stop'].includes(m.action)){manualClimatePending=true;beginClimateProgress(m.action,target);}
 return command('/api/vehicle/'+m.action,m.action==='start'&&Number.isFinite(target)?{targetTemperatureC:target,...(window.selectedClimateSettings?.()?{climateSettings:window.selectedClimateSettings()}: {})}:{});
}

// V7.2.7: one modal follows a single durable START/STOP operation. Closing it never cancels or replays a command.
function climateNoopMessage(result){return result==='already_on'?'目前空調已啟用':result==='already_off'?'目前空調已關閉':result==='already_on_after_temperature'?'目前空調已啟用（溫度處理後確認）':'';}
function beginClimateProgress(action,target){
 clearTimeout(climateProgressTimer);
 climateProgress={id:newId(),action,target,started:Date.now(),active:true,accepted:false,terminal:null};
 const d=$('v727ClimateProgress');if(!d.open)d.showModal();renderClimateProgress();
}
// V7.3.3: standalone settings share the progress dialog, but not START/STOP state.
function renderSettingsProgress(t){
 const d=$('v727ClimateProgress'),same=status?.operationId===t.id;
 d.classList.add('v760-compact-progress');$('v727ProgressClose').hidden=false;
 const candidate=status?.temperatureCommand;
 // Never display evidence from an older command or a different client.
 const current=candidate?.operationId===t.id?candidate:null;
 if(current)t.lastSettings=current;
 const m=t.lastSettings,terminal=t.terminal;
 let title='正在讀取原有空調設定',detail='正在送出設定請求，先讀取車端設定。',kind='pending';
 let note='只寫入設定，不會主動開啟或關閉空調。';
 if(t.receiptUnknown&&!same){title='正在確認原操作';detail='未收到接單回應，正在查詢原操作編號，不會重送。';}
 else if(m?.result==='submitting'){title='正在傳送設定';detail='正在將目標溫度與選取的空調設定送往 Audi Server。';}
 else if(m?.result==='confirming'){title='正在確認設定';detail='等待 Audi 與車端回報，逐項比對所有修改欄位。';}
 else if(['vehicle_confirmed','already_set'].includes(m?.result)){
  title='設定完成';detail=m.result==='already_set'?'車端設定已符合要求，本次未重送。':'已取得車端設定確認。';
  detail+=' 正在重新讀取車況並刷新介面…';
 }
 if(terminal){
  if(terminal.state==='succeeded'){
   title='設定完成';kind='success';
   const already=m?.result==='already_set'?'車端設定原已符合要求，未重送。':'空調設定已獲車端確認。';
   if(t.finalStatusUnavailable||!current){detail=already+' 但無法確認最新畫面，請手動讀取車況。';note='設定已確認，不需要重送；請重新讀取車況。';}
   else if(m?.refreshState==='saved'){detail=already+' 已重新讀取車況並刷新介面。';note='視窗將自動關閉。';}
   else if(m?.refreshState==='partial'){detail=already+' 已刷新部分車況，部分資料未回報。';note='視窗將自動關閉；請查看資料回報時間。';}
   else {detail=already+' 車況刷新未完成'+(m?.refreshError?'：'+msg(m.refreshError):'。');note='請手動讀取車況，不需要重送設定。';}
  }else{const uncertain=terminal.state==='outcome_unknown';kind=uncertain?'unknown':'failed';title=uncertain?'設定結果尚未確認':'設定未完成';detail=msg(terminal.error||terminal.state);note='請先讀取車況或查看 myAudi，不會自動重送設定。';}
 }
 if(!terminal&&Date.now()-t.started>=30000){title='等待設定結果';detail='已達 30 秒確認期限，正在取得最後結果。';note='請勿重送設定；可關閉視窗繼續確認原操作。';}
 d.dataset.phase=kind;
 text('v727ProgressTitle','傳送空調設定');text('v727ProgressState',title);text('v727ProgressDetail',detail);text('v727ProgressTarget',Number.isFinite(t.target)?t.target.toFixed(1)+'°C':'—');text('v727ProgressId',t.id);text('v727ProgressNote',note);
 const cloud={not_checked:'尚未查詢',accepted:'已接收',in_progress:'處理中',successful:'雲端成功',failed:'雲端失敗',not_listed:'尚未列出',no_request_id:'未提供編號',pending_unavailable:'暫時無法查詢',unrecognized:'無法辨識'};
 text('v727ProgressEvidence',m?[(cloud[m.cloudState]||'待確認'),m.httpStatus?'HTTP '+m.httpStatus:'',m.polls?'第 '+m.polls+' 次查詢':'',m.audiCode?'Audi '+m.audiCode:'',m.refreshState==='reading'?'讀取車況中':m.refreshState==='saved'?'車況已刷新':m.refreshState==='partial'?'部分刷新':m.refreshState==='failed'?'刷新未完成':''].filter(Boolean).join(' · '):'尚未查詢');
 const icon=$('v727ProgressIcon');icon.dataset.state=kind;icon.textContent=kind==='success'?'✓':kind==='failed'?'!':kind==='unknown'?'?':'';$('v727ProgressBar').hidden=!!terminal;
 text('v727ProgressClose',terminal?'完成':'背景繼續');text('v727ProgressElapsed',Math.max(0,Math.floor(((t.finished??Date.now())-t.started)/1000))+' 秒');
 for(const id of ['v706ClimateStopProgress','v70ClimateStopProgress'])$(id).hidden=!t.active||d.open;
}
function renderClimateProgress(){
 const t=climateProgress;if(!t)return;
 if(t.action==='temperature')return renderSettingsProgress(t);
 const d=$('v727ClimateProgress');const verb=t.action==='start'?'開啟':'關閉';
 d.classList.add('v760-compact-progress');
 const same=status?.operationId===t.id;
 const current=(same||t.terminal?.state==='succeeded'&&!t.finalStatusUnavailable)&&status?.climateCommand?.command===t.action?status.climateCommand:null;
 if(current)t.lastCommand=current;const m=current??t.lastCommand;
 const temp=same&&t.action==='start'?status.temperatureCommand:null;
 const terminal=t.terminal;let title='正在讀取車況',detail='等待本機服務接單；先確認目前空調狀態，再決定是否需要送出指令。',kind='pending';
 let note='等待原廠與車端確認，不會重複送出指令。';
 if(t.receiptUnknown&&!same){title='正在確認原操作';detail='未收到接單回應，正在依原操作編號查詢，不會重新送出。';}
 if(t.accepted||same){
  title='確認遠端是否已'+verb+'空調';detail='已接單，正在等待 Audi 與車端回報。';
  if(m?.result==='preflight'){title='正在讀取車況';detail='確認遠端空調目前狀態；若已符合要求，不會送出啟停或溫度指令。';}
  else if(m?.result==='waking'){title='正在喚醒車輛';detail='空調回報過期或未知，正在送出一次喚醒請求。';}
  else if(m?.result==='wake_confirming'){title='正在喚醒車輛';detail='等待 Audi 回應並重新讀取空調狀態（最多 30 秒）。雲端成功與車端時間戳分開確認。';}
  else if(m?.result==='wake_cooldown_rechecking'){title='正在重新讀取車況';detail='3 分鐘內已有喚醒請求，本次不重複喚醒；正在讀取有效的空調狀態（最多 3 次、30 秒）。';}
  else if(m?.result==='wake_rechecking'){title='正在重新確認空調狀態';detail='已讀取可用的空調回報，確認是否需要送出空調指令。';}
  else if(m?.result==='wake_cloud_only'){title='喚醒雲端已確認';detail='空調時間戳仍較舊，將依本次指定操作繼續；尚未確認實車喚醒或空調啟停。';}
  else if(temp&&['reading','submitting','confirming'].includes(temp.result)){title='正在設定目標溫度';detail=(temp.result==='reading'?'讀取現有空調設定':temp.result==='submitting'?'送出目標溫度':'確認目標溫度設定')+'，完成後才會開啟空調。';}
  if(m?.wakeCloudOnly)note='喚醒雲端成功，但空調時間戳未更新；仍須確認本次空調控制的車端結果。';
  if(climateNoopMessage(m?.result)){title=climateNoopMessage(m.result);detail='無需重複'+verb+'空調，正在刷新車況…';note='未送出本次'+verb+'指令。';}
  if(m?.result==='vehicle_confirmed'){kind='success';title='已成功'+verb+'空調';detail=m.refreshState==='failed'?'車端已確認，車況刷新未完成。':'車端已確認，正在讀取車況刷新資訊…';note='空調控制已確認，正在更新完整車況。';}
 }
 if(!terminal&&Date.now()-t.started>=30000&&m?.cloudState==='successful'&&m?.result==='confirming'){title='Audi 雲端已確認，等待車端';detail='可關閉視窗，由後端繼續確認原指令；尚未確認空調啟停。';note='30 秒為快速確認窗口，不是失敗期限。請勿重送。';}
 if(terminal){
  if(terminal.state==='succeeded'){
   const noop=climateNoopMessage(terminal.result);title=noop||'已成功'+verb+'空調';kind='success';
   detail=t.finalStatusUnavailable?'車端已確認，但暫時無法更新本機畫面，請稍後讀取車況。':m?.refreshState==='saved'?'已完成車況讀取及畫面更新。':m?.refreshState==='partial'?'已保存部分車況；請查看各欄位回報時間及資料回報明細。':m?.refreshState==='failed'?'空調已確認，但車況刷新失敗：'+msg(m.refreshError):'車端操作已確認；請查看車況更新時間。';
   note=m?.refreshState==='failed'?'請手動讀取車況；不需要重送空調指令。':'車況時間以 Audi 實際回報為準。';
   if(noop){detail='本次未送出'+verb+'空調指令。'+(terminal.result==='already_on_after_temperature'?'已處理目標溫度；':'')+(t.finalStatusUnavailable||!m?'請稍後讀取車況更新畫面。':m.refreshState==='failed'?'車況刷新失敗，請稍後手動讀取。':m.refreshState==='partial'?'已刷新部分車況。':'已刷新車況。');note='無需重複操作；仍以最新車端回報為準。';}
  }else{const uncertain=terminal.state==='outcome_unknown';kind=uncertain?'unknown':'failed';title=uncertain?'空調結果尚未確認':verb+'空調未完成';detail=msg(terminal.error||terminal.state);note='請先讀取車況或查看 myAudi；不會自動重送空調指令。';}
 }
 // V7.6.0: concise presentation only; retain full result and diagnostic data.
 d.dataset.phase=kind;
 if(kind==='pending'&&!terminal){
  const phase=m?.result;
  if(t.receiptUnknown&&!same){title='正在確認原操作……';note='正在確認先前的請求，不會重複送出指令。';}
  else if(['waking','wake_confirming','wake_cooldown_rechecking','wake_rechecking','wake_cloud_only'].includes(phase)){
   title=phase==='waking'||phase==='wake_confirming'?'正在連線至車輛……':'正在確認車況……';
   note=phase==='wake_cooldown_rechecking'?'正在重新讀取車況，不會重複喚醒車輛。':'正在確認車況，請稍候。';
  }else if(temp&&['reading','submitting','confirming'].includes(temp.result)){
   title='正在設定空調溫度……';note='完成溫度設定後，將繼續開啟空調。';
  }else if(phase==='confirming'||phase==='submitting'){
   title=phase==='submitting'?'呼叫遠端伺服器……':'正在'+verb+'空調……';note='正在等待車端回應與確認。';
  }else if(!climateNoopMessage(phase)){title='呼叫遠端伺服器……';note='正在等待車端回應與確認。';}
  if(Date.now()-t.started>=30000)note+=' 可關閉視窗，繼續確認；請勿重送。';
 }
 $('v727ProgressClose').hidden=!terminal&&Date.now()-t.started<30000;
 text('v727ProgressTitle','遠端'+verb+'空調');text('v727ProgressState',title);text('v727ProgressDetail',detail);text('v727ProgressTarget',t.action==='start'&&Number.isFinite(t.target)?t.target.toFixed(1)+'°C':'—');text('v727ProgressId',t.id);text('v727ProgressNote',note);
 const cloud={not_checked:'尚未查詢',accepted:'已接收',in_progress:'處理中',successful:'雲端成功',failed:'雲端失敗',not_listed:'尚未列出',no_request_id:'未提供編號',pending_unavailable:'暫時無法查詢',unrecognized:'無法辨識'};
 text('v727ProgressEvidence',m?[(cloud[m.cloudState]||'待確認'),m.httpStatus?'HTTP '+m.httpStatus:'',m.polls?'第 '+m.polls+' 次查詢':'',['on','off'].includes(m.lastPoll?.climateState)?'車端 '+m.lastPoll.climateState.toUpperCase():climateNoopMessage(m.result)?'車端 '+(m.result==='already_off'?'OFF':'ON'):'',m.audiCode?'Audi '+m.audiCode:''].filter(Boolean).join(' · '):temp?['溫度設定',temp.httpStatus?'HTTP '+temp.httpStatus:'',temp.polls?'第 '+temp.polls+' 次查詢':''].filter(Boolean).join(' · '):'尚未查詢');
 const icon=$('v727ProgressIcon');icon.dataset.state=kind;icon.textContent=kind==='success'?'✓':kind==='failed'?'!':kind==='unknown'?'?':'';$('v727ProgressBar').hidden=!!terminal;
 text('v727ProgressClose',terminal?'完成':'背景繼續');
 text('v727ProgressElapsed',Math.max(0,Math.floor(((t.finished??Date.now())-t.started)/1000))+' 秒');
 for(const id of ['v706ClimateStopProgress','v70ClimateStopProgress'])$(id).hidden=!t.active||d.open;
}
function finishClimateProgress(op){
 const t=climateProgress;if(!t?.active||op.id!==t.id)return;
 t.active=false;t.finished=Date.now();t.terminal=op;renderClimateProgress();
 const setting=t.action==='temperature',m=status?.temperatureCommand;
 const refreshed=setting?m?.operationId===t.id&&['saved','partial'].includes(m.refreshState):status?.climateCommand?.refreshState!=='failed';
 if(op.state==='succeeded'&&!t.finalStatusUnavailable&&refreshed)climateProgressTimer=setTimeout(()=>{if(climateProgress===t&&$('v727ClimateProgress').open)$('v727ClimateProgress').close();},3500);
}
$('v727ProgressClose').onclick=()=>$('v727ClimateProgress').close();
$('v727ClimateProgress').addEventListener('close',renderClimateProgress);
for(const id of ['v706ClimateStopProgress','v70ClimateStopProgress'])$(id).onclick=()=>{if(climateProgress){$('v727ClimateProgress').showModal();renderClimateProgress();}};
// Calculate from the car's report timestamp; polling the local API must not reset the timer.
window.renderClimateCountdown=()=>{
 const authorized=status?.mode==='simulation'||accountReady(),o=status?.observation??snapshot?.observation;
 const stamp=Date.parse(o?.capturedAt??''),n=o?.remainingMinutes;
 const valid=authorized&&o?.state==='on'&&typeof n==='number'&&Number.isFinite(n)&&n>=0&&Number.isFinite(stamp)&&stamp<=Date.now();
 const seconds=valid?Math.max(0,Math.ceil(n*60-(Date.now()-stamp)/1000)):null;
 const label=seconds===null?(authorized&&o?.state==='off'?'00:00':'—'):String(Math.floor(seconds/60)).padStart(2,'0')+':'+String(seconds%60).padStart(2,'0');
 for(const id of ['v716ClimateRemaining','v70ClimateRemaining']){text(id,label);$(id).title=valid?'依車端最後回報估算倒數；到期仍需確認車端狀態。':'';}
 const meta=valid?(seconds===0?'倒數已到期，等待車端確認':date(o.capturedAt)+' · 估算倒數'):authorized&&o?.state==='off'?'車端回報已關閉':'尚無有效剩餘時間回報';
 for(const id of ['v716ClimateRemainingMeta','v70ClimateRemainingMeta'])text(id,meta);
 window.renderSportGauge?.('v716Remaining',seconds===null?(authorized&&o?.state==='off'?0:null):seconds/60,0,Math.max(30,Math.ceil((valid?n:0)/30)*30),'分鐘',false);
};
setInterval(()=>{window.renderClimateCountdown();if(climateProgress?.active)renderClimateProgress();},1000);

function syncQuickActions(){const b=$('quick-read'),label=hasReadTracking()?'查看讀取進度':'讀取車況';text('quick-label-read',label);b.setAttribute('aria-label',label);b.setAttribute('title',label);}
function closeQuickMenu(){$('quickRail').setAttribute('data-expanded','false');$('quickToggle').setAttribute('aria-expanded','false');$('quickToggle').setAttribute('aria-label','展開快捷操作');}
$('quickToggle').onclick=()=>{const open=$('quickToggle').getAttribute('aria-expanded')!=='true';$('quickRail').setAttribute('data-expanded',String(open));$('quickToggle').setAttribute('aria-expanded',String(open));$('quickToggle').setAttribute('aria-label',open?'收合快捷操作':'展開快捷操作');};
let quickFeedbackTimer=null;
if(document.addEventListener)document.addEventListener('keydown',e=>{if(e.key==='Escape')closeQuickMenu();});
function vehicleAction(action){if($('quick-'+action).disabled)return;if(action!=='read'&&!confirm('確認喚醒車輛？此操作會要求車輛主動回報最新狀態，可能消耗少量電力。'))return;quickInitiated=action!=='read';clearTimeout(quickFeedbackTimer);$('quickFeedback').hidden=true;closeQuickMenu();if(action!=='read'){showMessage('正在送出操作請求…');}return command('/api/vehicle/'+action);}
for(const action of quickCommands){$('quick-'+action).addEventListener('click',()=>vehicleAction(action));}
$('quick-climate').addEventListener('click',()=>toggleClimate());
for(const [id,action] of [['v706Climate','start'],['v706ClimateStop','stop'],['v70Climate','start'],['v70ClimateStop','stop']])$(id)?.addEventListener('click',()=>toggleClimate(action));
$('climateRecoveryStop')?.addEventListener('click',()=>{const b=$('climateRecoveryStop');if(!status||b.hidden||b.disabled||waiting||status.busy||!status.recoveryRequired||status.camper.active||!status.controlsEnabled||!(status.mode==='simulation'||accountReady()))return;if(confirm('前次空調指令尚未確認。確定要另外送出一次關閉空調指令以復原？')){manualClimatePending=true;beginClimateProgress('stop');return command('/api/vehicle/stop');}});
for(const id of ['vcQuickCamp','vcQuickGuard','vcQuickHealth','vcQuickCost','vcQuickParking','vcQuickStations','scNight']){$(id).addEventListener('click',()=>closeQuickMenu());}
$('vcQuickCamp').addEventListener('click',v751OpenCamp);$('vcCampCard').addEventListener('click',v751OpenCamp);
for(const [id,target] of [['vcQuickParking','parkingLocationCard'],['vcQuickStations','parkingStationsCard']])$(id).addEventListener('click',()=>{
 const pos=accountReady()?parkingCoordinates(snapshot?.fields?.filter(f=>f.group==='position')??[]):null;if(pos){window.open(id==='vcQuickParking'?parkingMapUrl(pos):parkingNearbyUrl(pos),'_blank','noopener,noreferrer');return;}
 $('tab-parking').click();renderParking();const node=$('parkingMaps').hidden?$('parkingStatus'):$(target);node.scrollIntoView({block:'start'});if(node.tabIndex===-1)node.focus({preventScroll:true});
});
$('campReadStatus').onclick=()=>readVehicle();$('campWakeStatus').onclick=()=>vehicleAction('refresh');$('camperStart').onclick=()=>{if(!status||$('camperStart').disabled)return;try{const cfg=settings();if(!confirm('確認車輛已安全停妥，並啟動露營模式？\n總時長 '+Number((cfg.totalMinutes/60).toFixed(3))+' 小時；'+(cfg.minBatteryPercent===null?'未啟用電量保護':'停止電量 '+cfg.minBatteryPercent+'%')+'。\n已開啟的遠端空調將直接接管；如需啟動新空調，仍須確認車輛已熄火。請保持有人監督。'))return;camperCommand('start');}catch(e){showMessage(msg(e.message));}};$('camperUpdate').onclick=()=>camperCommand('update');$('camperStop').onclick=()=>camperCommand('stop');$('protect').onchange=()=>{$('threshold').disabled=!$('protect').checked;};$('saveVin').onclick=()=>{if(status?.vehicleConfigured)return;const vin=$('vin').value.trim().toUpperCase();if(!/^[A-HJ-NPR-Z0-9]{17}$/.test(vin)){text('accountMessage',msg('invalid_vehicle_id'));return;}return account('/api/vehicle/configure',{vin},'vin');};$('finishLogin').onclick=()=>account('/audi/callback',{callback:$('callback').value},'callback');$('reset').onclick=()=>{if(confirm('確定清除本機車輛、授權、保存快照、行駛、充電與露營紀錄？不會操作實車。'))account('/api/vehicle/reset',{confirmed:true});};$('setBattery').onclick=()=>account('/api/simulation/battery',{percent:Number($('simBattery').value)});if($('setDrive'))$('setDrive').onclick=()=>account('/api/simulation/drive',{state:$('simDrive').value});
// History is local-only. Load once per entry (including keyboard and hash navigation).
let historyRequest=null,historyVisible=false;
function history(){
 if(historyRequest)return historyRequest;
 text('historyStatus','正在讀取本機紀錄…');
 $('history').setAttribute('aria-busy','true');$('historyChart').hidden=true;$('historyTable').hidden=true;
 $('historyRows').replaceChildren();lastChartData=null;
 historyRequest=(async()=>{try{
  const data=await api('/api/history',undefined,15000);
  if(!Array.isArray(data))throw new Error('本機紀錄格式異常');
  const tbody=$('historyRows');
  for(const s of data){const tr=document.createElement('tr');for(const v of [date(s.savedAt),s.observation?.battery==null?'—':s.observation.battery+'%',s.fields?.find(f=>f.id==='range')?.display??'—',s.observation?.state??'—',s.complete?'完整':'部分']){const td=document.createElement('td');td.textContent=v;tr.append(td);}tbody.append(tr);}
  draw(data.slice().reverse());$('historyChart').hidden=!data.length;$('historyTable').hidden=!data.length;
  text('historyStatus',data.length?'已載入 '+data.length+' 筆本機紀錄。':'尚無本機車況紀錄。');
 }catch(e){$('historyRows').replaceChildren();lastChartData=null;text('historyStatus','無法讀取本機紀錄：'+msg(e.message)+'。請切換至其他分頁後再返回重試。');}
 finally{$('history').setAttribute('aria-busy','false');historyRequest=null;}})();
 return historyRequest;
}
function syncHistoryTab(){const visible=!$('history').hidden;if(visible&&!historyVisible)void history();historyVisible=visible;}
let lastChartData=null;
document.addEventListener?.('audi-theme-change',()=>{if(lastChartData!==null)draw(lastChartData);});
function draw(data){lastChartData=data;const palette=typeof getComputedStyle==='function'?getComputedStyle(document.documentElement):null;const color=(key,fallback)=>palette?.getPropertyValue(key).trim()||fallback;const c=$('chart'),ctx=c.getContext('2d'),w=c.width,h=c.height;ctx.clearRect(0,0,w,h);ctx.font='14px system-ui';ctx.fillStyle=color('--muted','#5c6d74');ctx.strokeStyle=color('--line','#c6d1d4');ctx.lineWidth=1;for(let n=0;n<=100;n+=25){const y=h-30-n*(h-50)/100;ctx.beginPath();ctx.moveTo(50,y);ctx.lineTo(w-20,y);ctx.stroke();ctx.fillText(n+'%',5,y+4);}let last=null;ctx.strokeStyle=color('--blue','#235f76');ctx.lineWidth=2;for(let i=0;i<data.length;i++){const v=data[i].observation.battery;if(v==null){last=null;continue;}const x=50+i*(w-70)/Math.max(1,data.length-1),y=h-30-v*(h-50)/100;if(last){ctx.beginPath();ctx.moveTo(...last);ctx.lineTo(x,y);ctx.stroke();}ctx.fillStyle=color('--blue','#235f76');ctx.beginPath();ctx.arc(x,y,4,0,Math.PI*2);ctx.fill();last=[x,y];}if(!data.length)ctx.fillText('尚無快照',w/2-30,h/2);}
if(typeof MutationObserver==='function'){new MutationObserver(syncHistoryTab).observe($('history'),{attributes:true,attributeFilter:['hidden']});syncHistoryTab();}
update();setInterval(update,2000);setInterval(checkReadProgress,2000);setInterval(()=>{if($('readProgress').open&&readTracking&&!readTerminal())text('readProgressElapsed',Math.max(0,Math.floor((Date.now()-readTracking.started)/1000))+' 秒');if($('readProgress').open)renderReadCloseCountdown();},1000);

// Refresh all controls after access post-close read completes.
window.renderAllAfterAccess=()=>render();

// V7.4.2: explicit one-shot writes share the normal operation worker and CSRF gate.
let v742Action=null,v742Draft=null,v742LastFlash=0;
let v749CloseTimer=null,v749CountdownTimer=null;
function v749CancelClose(){clearTimeout(v749CloseTimer);clearInterval(v749CountdownTimer);v749CloseTimer=v749CountdownTimer=null;const el=$('v749ActionCountdown');if(el)el.hidden=true;}
function v749ScheduleClose(){
 v749CancelClose();const d=$('v742ActionDialog');if(!d.open)return;
 const end=Date.now()+5000,el=$('v749ActionCountdown');el.hidden=false;
 const tick=()=>{text('v749ActionCountdown',Math.max(0,Math.ceil((end-Date.now())/1000))+' 秒後自動關閉');};tick();
 v749CountdownTimer=setInterval(tick,200);v749CloseTimer=setTimeout(()=>{v749CancelClose();if(d.open)d.close();},5000);
}
function v749Steps(completed,active=-1,failed=-1){const el=$('v749RestartSteps');if(!el)return;for(const [i,li] of Array.from(el.children).entries()){li.dataset.state=i===failed?'failed':i<completed?'done':i===active?'active':'pending';}}

function v755FlashSteps(completed,active=-1,failed=-1){for(const [i,li] of Array.from($('v755FlashSteps').children).entries())li.dataset.state=i===failed?'failed':i<completed?'done':i===active?'active':'pending';}
function v755FlashIcon(state,label){const el=$('v755FlashIcon');el.dataset.state=state;el.textContent=state==='success'?'✓':state==='failed'?'!':state==='unknown'?'?':'';text('v755FlashState',label);}
function v755FlashRender(){const a=v742Action,f=status?.flashView;if(!['flash','horn'].includes(a?.kind)||!a.id||f?.operationId!==a.id)return;const stages={preflight:0,parking:1,submitting:2,confirming:3,refreshing:4};const i=stages[f.stage];if(i===undefined)return;v755FlashSteps(i,i);text('v742ActionMessage',['確認車況中…','讀取停車位置中…',a.kind==='horn'?'傳送鳴笛及閃燈指令中…':'傳送閃燈指令中…','等待 Audi 確認指令結果…','Audi 指令已確認，正在更新車況…'][i]);}
function v742Allowed(authorized){return !!(authorized&&status?.controlsEnabled&&status.vehicleConfigured&&!waiting&&!manualClimatePending&&!operation&&!v751CampTrack?.pending&&!status.busy&&!status.camper?.active&&status.observation?.driveState!=="on");}
function v742ChargeControl(fields){
 const el=(tag,cls,content)=>{const e=document.createElement(tag);e.className=cls;if(content!==undefined)e.textContent=content;return e;};
 const panel=el('div','v742-target-panel');panel.append(el('h4','','設定全域充電目標'));
 const field=latestField(fields,'target_soc');const value=field?.quality==='ok'?field.number:null;
 panel.append(el('p','note','車端最近回報：'+(Number.isFinite(value)?value+'%':'待確認')+'。此設定不修改個別充電地點的目標。'));
 const row=el('div','v742-target-row'),input=document.createElement('input');input.type='number';input.id='v742Target';input.min='20';input.max='100';input.step='1';input.setAttribute('aria-label','目標電量百分比');input.value=v742Draft??(Number.isFinite(value)?value:'');input.addEventListener('input',()=>{v742Draft=input.value;v742Render(status?.mode==='simulation'||!!authState.hasTokens&&!authState.blocked);});
 const btn=el('button','secondary','傳送充電目標');btn.type='button';btn.id='v742TargetSend';btn.addEventListener('click',()=>{const n=input.valueAsNumber;if(Number.isInteger(n)&&n>=20&&n<=100&&confirm('確認車輛已停妥，將全域充電目標設為 '+n+'%？'))v742Start('charge_target',{targetSoc:n});});row.append(input,el('span','','%'),btn);panel.append(row);return panel;
}
function v742Render(authorized){v755FlashRender();const allowed=v742Allowed(authorized);const flash=$('v742Flash'),target=$('v742Target'),send=$('v742TargetSend');if(flash)flash.disabled=!allowed||(status.mode!=='simulation'&&!parkingCoordinates(snapshot?.fields??[]))||Date.now()-v742LastFlash<30000;if($('v756Horn'))$('v756Horn').disabled=flash.disabled;if(target)target.disabled=!allowed;if(send)send.disabled=!allowed||!Number.isInteger(target?.valueAsNumber)||target.valueAsNumber<20||target.valueAsNumber>100||!Number.isFinite(latestField(snapshot?.fields??[],'target_soc')?.number);}
function v742Start(kind,extra={}){const auth=status.mode==='simulation'||!!authState.hasTokens&&!authState.blocked;const signal=['flash','horn'].includes(kind),horn=kind==='horn';if(!(kind==='restart'?v743Allowed(auth):v742Allowed(auth)))return;if(signal&&(Date.now()-v742LastFlash<30000||status.mode!=='simulation'&&!parkingCoordinates(snapshot?.fields??[])))return;v749CancelClose();v742Action={kind,id:null};$('v749RestartSteps').hidden=kind!=='restart';$('v755FlashProgress').hidden=!signal;text('v742ActionClose',signal?'背景繼續':'關閉');if(signal){text('v756SignalNote',horn?'鳴笛及閃燈 3 秒（實車支援待確認）。請確認停車及周遭環境。':'僅閃燈 10 秒，不鳴笛。請確認車輛已安全停妥。');$('v755FlashSteps').setAttribute('aria-label',horn?'鳴笛執行進度':'閃燈執行進度');$('v755FlashSteps').children[2].textContent=horn?'傳送鳴笛及閃燈指令':'傳送閃燈指令';v755FlashSteps(0,0);v755FlashIcon('pending','執行中');v742LastFlash=Date.now();}if(kind==='restart')v749Steps(0,0);text('v742ActionTitle',kind==='restart'?'重啟空調':horn?'遠端鳴笛':kind==='flash'?'遠端閃燈尋車':'設定充電目標');text('v742ActionMessage','處理中，等待 Audi 回報…請勿重複送出。');const d=$('v742ActionDialog');if(!d.open)d.showModal();void command('/api/vehicle/'+kind,{...extra,confirmedParked:true});}
function v742Finish(op){if(!v742Action||op.id!==v742Action.id)return;if(['flash','horn'].includes(v742Action.kind)){
 const horn=v742Action.kind==='horn',name=horn?'鳴笛':'閃燈';
 const success=op.state==='succeeded'&&(op.result===(horn?'horn_cloud_confirmed':'flash_cloud_confirmed')||op.result==='simulation_confirmed'),sim=status.mode==='simulation',unknown=op.state==='outcome_unknown'||op.state==='succeeded'&&!success;
 if(success){const f=status?.flashView,refresh=f?.operationId===op.id?f.refreshState:null;v755FlashSteps(refresh==='saved'?5:4,-1,refresh==='failed'?4:-1);v755FlashIcon('success',sim?'模擬'+name+'完成':horn?'鳴笛指令成功':'已閃燈');text('v742ActionMessage',(sim?'離線模擬完成（未操作實車）':horn?'鳴笛指令成功：Audi 雲端已確認；實際聲光仍須現場確認。':'已閃燈：Audi 雲端已確認指令成功；實際燈光仍須目視確認。')+(refresh==='failed'?' 車況更新失敗，請手動讀取。':refresh==='saved'?' 已讀取車況，請參考各欄位回報時間。':''));showMessage(sim?'模擬'+name+'完成':horn?'鳴笛指令成功（Audi 雲端確認）':'已閃燈（Audi 雲端確認）');if(horn)v749ScheduleClose();}
 else{const f=status?.flashView,i=f?.operationId===op.id?({preflight:0,parking:1,submitting:2,confirming:3,refreshing:4}[f.stage]??0):0;v755FlashSteps(i,-1,i);v755FlashIcon(unknown?'unknown':'failed',unknown?name+'結果未確認':name+'失敗');text('v742ActionMessage',unknown?'指令結果未確認，請勿重送。':msg(op.error||op.state));}
 text('v742ActionClose','關閉');v742Action=null;return;
 }if(v742Action.kind==='restart'){
 const r=status?.restartView;const time=(n)=>Number.isFinite(n)?n+' 分鐘':'未回報';const stamp=(t)=>{const d=new Date(t??'');return Number.isFinite(d.getTime())?d.toLocaleTimeString('zh-TW',{hour12:false,hour:'2-digit',minute:'2-digit',second:'2-digit'}):'未回報';};const own=r?.operationId===op.id,comparison=own?'（續接前 '+time(r.beforeMinutes)+'；最新回報 '+time(r.afterMinutes)+'；車端時間 '+stamp(r.beforeAt)+' → '+stamp(r.afterAt)+'）':'',cloud=own&&status?.climateCommand?.cloudState==='successful'?(status.climateCommand.command==='stop'?'STOP 雲端已回報成功；':'START 雲端已回報成功；'):'',label=op.state==='succeeded'?'車端已確認重新啟動（OFF → ON）。'+(r?.timerExtended===true?'計時延長。':r?.timerExtended===false?'計時未確認延長。':''):op.state==='outcome_unknown'?(r?.stage==='stopping'?'STOP 結果未確認，未送出 START。':r?.stage==='starting'?'STOP 已確認，START 結果未確認。':'指令結果未確認。')+'請先查看車況，勿重送。':(r?.stage==='starting'?'STOP 已確認，重新啟動未完成。':'')+msg(op.error||op.state);
 const success=op.state==='succeeded',refresh=own?status?.climateCommand?.refreshState:null,localFailed=v742Action.finalStatusUnavailable===true;
 const readText=localFailed?'本機畫面更新未確認，請手動讀取車況。':refresh==='saved'?'車況讀取完成，已更新畫面。':refresh==='partial'?'部分車況已更新，請查看各欄位回報時間。':refresh==='failed'?'車況讀取失敗：'+msg(status?.climateCommand?.refreshError||'status_unavailable')+'，請手動讀取車況。':'車況刷新結果未確認，請手動讀取車況。';
 if(success){v749Steps(refresh==='saved'||refresh==='partial'?4:3,-1,localFailed||!['saved','partial'].includes(refresh)?3:-1);text('v742ActionMessage','執行成功。'+cloud+label+comparison+' '+readText+(status.mode==='simulation'?'（離線模擬）':''));showMessage('重啟空調執行成功。'+readText);v749ScheduleClose();}
 else {v749Steps(r?.stage==='starting'?2:r?.stage==='stopping'?1:0,-1,r?.stage==='starting'?2:r?.stage==='stopping'?1:0);text('v742ActionMessage',cloud+label+comparison+(status.mode==='simulation'?'（離線模擬）':''));}
 v742Action=null;return;
 }const label=op.state==='succeeded'?(status.mode==='simulation'?'離線模擬完成（未操作實車）':op.result==='flash_cloud_confirmed'?'Audi 雲端已確認指令成功；實際燈光仍須目視確認。':op.result==='charge_target_already_set'?'車端已是指定目標，未重送。':'新車端回報已確認充電目標。'):op.state==='outcome_unknown'?'指令結果未確認，請勿重送。':msg(op.error||op.state);text('v742ActionMessage',label);v742Action=null;v742Draft=null;}
$('v742Flash').addEventListener('click',()=>{if(!$('v742Flash').disabled)v742Start('flash');});
$('v756Horn').addEventListener('click',()=>{if(!$('v756Horn').disabled&&confirm('確認車輛已安全停妥、周遭允許鳴笛？將送出 3 秒鳴笛及閃燈指令。'))v742Start('horn');});
$('v742ActionClose').addEventListener('click',()=>$('v742ActionDialog').close());
$('v742ActionDialog').addEventListener('close',()=>{if(!$('v742ActionDialog').open)v749CancelClose();});
function v743Allowed(authorized){const o=status?.observation,t=Date.parse(o?.capturedAt??'');const campAllowed=!!(authorized&&status?.camper?.active&&status.camperActionsAvailable&&status.controlsEnabled&&status.vehicleConfigured&&!waiting&&!manualClimatePending&&!operation&&!v751CampTrack?.pending&&o?.driveState!=='on');return (campAllowed||v742Allowed(authorized)&&!status.recoveryRequired)&&o?.state==='on'&&Number.isFinite(t)&&t<=Date.now()&&Date.now()-t<=180000&&Number.isFinite(o.remainingMinutes)&&o.remainingMinutes*60000>Date.now()-t;}
// V7.4.4: both climate panels share the existing one-shot ReStart handler and modal.
function v743Render(authorized){
 const hidden=true,disabled=true; // V7.7.6: normal climate surfaces show STOP only while running. Restart backend and camper renewal retained.
 for(const id of ['v743Restart','v744RestartCockpit']){const b=$(id);if(!b)continue;b.hidden=hidden;b.disabled=disabled;b.setAttribute('aria-busy',String(!!(waiting||operation||status?.busy&&!status.camperActionsAvailable)));}
 $('v743RestartHint').hidden=hidden;$('v749ParkHint').hidden=hidden;
 if(v742Action?.kind==='restart'&&v742Action.id&&status?.operationId===v742Action.id&&status?.busy){
  const m=status.climateCommand,r=status.restartView,minutes=n=>Number.isFinite(n)?n+' 分鐘':'待回報';
  const stage=r?.stage==='confirmed'?'執行成功，正在讀取車況並更新畫面':r?.stage==='stopping'?'第 1 階段：STOP，等待車端 OFF':r?.stage==='starting'?'第 2 階段：START（無 Body），等待車端 ON':'確認目前車況';
  const active=r?.stage==='confirmed'?3:r?.stage==='starting'?2:r?.stage==='stopping'?1:0;v749Steps(active,active);
  text('v742ActionMessage',stage+'。'+(m?.cloudState==='successful'?' Audi 雲端已回報成功。':'')+' 續接前 '+minutes(r?.beforeMinutes)+'；最新回報 '+minutes(r?.afterMinutes)+'。請勿重送。');
 }
}
function v744RestartClick(){const auth=status?.mode==='simulation'||accountReady();if(!v743Allowed(auth)||climateDialogPending||hasReadTracking())return;v742Start('restart');}
for(const id of ['v743Restart','v744RestartCockpit'])$(id)?.addEventListener('click',v744RestartClick);

// V7.5.1: cockpit camping settings and independent startup tracking.
function v751CampPermission(){
 const o=status?.observation??snapshot?.observation,sim=status?.mode==='simulation';
 if(!status||!(sim||accountReady())||!status.controlsEnabled||!status.vehicleConfigured)return '請先完成車輛授權及控制設定。';
 if(waiting||manualClimatePending||operation||status.busy||v751CampTrack?.pending)return '有其他操作進行中。';
 if(status.recoveryRequired)return '前次空調結果未確認，請先確認關閉。';
 if(o?.driveState==='on')return '車輛運作中，請停妥並更新車況。';
 if(sim&&driveModel(o,true).state!=='off')return '模擬模式須確認停車。';
 if(sim&&!['on','off'].includes(o?.state))return '空調狀態未知，請先讀取車況。';
 return '';
}
function v751OpenCamp(){
 const d=$('v751CampModal');if(d.open)return;
 clearTimeout(v751CampCloseTimer);v751CampCloseTimer=null;
 if(!v751CampTrack?.pending){v751CampTrack=null;$('v751CampForm').hidden=false;$('v751CampProgress').hidden=true;$('v751Parked').checked=false;
 for(const [a,b] of [['v751Hours','hours'],['v751Threshold','threshold'],['v751Capacity','scCapacity'],['v751Load','scLoad']])$(a).value=$(b).value;$('v751Protect').checked=$('protect').checked;}
 d.showModal();v751RenderCamp();
}
function v751RenderCamp(){
 if(!status)return;const c=status.camper,b=$('v751CampBadge'),authorized=status.mode==='simulation'||accountReady();
 b.hidden=!c.active||!authorized;b.textContent=c.cycles>0?'露營模式啟動':'露營模式啟用中';b.dataset.state=c.cycles>0?'active':'pending';
 const hint=c.active?'露營模式已進入會話；關閉空調將同時停止露營。':v751CampPermission();
 $('v751CampHint').textContent=hint;$('v751CampEnable').disabled=c.active||!!hint||!$('v751Parked').checked;$('v751Threshold').disabled=!$('v751Protect').checked;
 if(v751CampTrack?.pending){
  const same=status.operationId===v751CampTrack.id||v751CampTrack.sessionId&&c.sessionId===v751CampTrack.sessionId;
  if(same&&c.active){v751CampTrack.sessionId=c.sessionId;const labels={preflight:'讀取車況、確認電量與停車條件',camper_initial_wake_recheck:'近期已喚醒，重新讀取車況',camper_initial_wake:'車況過期，沿用一般空調喚醒流程',camper_initial_start:'傳送一般空調啟動指令',wait_refresh:'等待最新車況',wait_start:'開啟空調，等待車端 ON',running:'空調已啟動，露營模式運作中',waiting_expiry:'空調已啟動'};text('v751CampStage',labels[c.phase]||'等待車端確認');
   if(c.cycles>0&&['running','waiting_expiry','renewing','camper_renew_stop','camper_renew_start'].includes(c.phase)){v751FinishCamp(true);return;}}
  if(!v751CampChecking&&!v751CampTrack.submitting&&(!same||!c.active))void v751CheckCamp();
 }
}
async function v751CheckCamp(){const t=v751CampTrack;if(!t?.pending||v751CampChecking)return;v751CampChecking=true;try{const op=await api('/api/operations/'+encodeURIComponent(t.id),undefined,10000);if(v751CampTrack!==t)return;if(['failed','outcome_unknown','succeeded'].includes(op?.state)){v751FinishCamp(false,op.error||status?.camper?.reason||'露營會話已結束，未確認啟用。');}}catch(e){if(v751CampTrack===t)text('v751CampStage','等待原操作結果，請勿重送。');}finally{v751CampChecking=false;}}
function v751FinishCamp(ok,error){const t=v751CampTrack;if(!t?.pending)return;t.pending=false;const d=$('v751CampModal');$('v751CampIcon').dataset.state=ok?'success':'failed';$('v751CampIcon').textContent=ok?'✓':'!';text('v751CampState',ok?'啟用成功':'露營未確認啟用');text('v751CampStage',ok?'空調已獲車端確認，露營模式已啟動。':msg(error));$('v751CampBar').max=1;$('v751CampBar').value=1;$('v751CampDone').hidden=false;text('v751CampResult',ok?'5 秒後自動關閉視窗。':'請查看車況與原因；不自動重送。');showMessage(ok?'露營模式啟用成功。':msg(error));if(ok&&d.open){clearTimeout(v751CampCloseTimer);v751CampCloseTimer=setTimeout(()=>{if(d.open)d.close();},5000);} }
async function v751StartCamp(extra,showModal){
 if(waiting||operation||v751CampTrack?.pending||status?.busy)return;
 const id=newId();v751CampTrack={id,pending:true,submitting:true};
 {$('v751CampForm').hidden=true;$('v751CampProgress').hidden=false;$('v751CampDone').hidden=true;$('v751CampIcon').dataset.state='pending';$('v751CampIcon').textContent='';$('v751CampBar').removeAttribute('value');text('v751CampState','正在啟用露營模式');text('v751CampStage','讀取目前車況並確認啟動條件…');text('v751CampResult','');}
 waiting=true;render();try{const op=await api('/api/camper/start',{requestId:id,...extra},15000);if(op.id!==id)throw new Error('operation_mismatch');if(op.state==='failed')v751FinishCamp(false,op.error);}catch(e){if([400,401,403,409,415,422].includes(e.httpStatus))v751FinishCamp(false,e.response?.error||e.message);else text('v751CampStage','指令結果待確認；追蹤原操作，不會重送。');}finally{if(v751CampTrack?.id===id)v751CampTrack.submitting=false;waiting=false;await update();render();}
}
$('v751CampEnable').onclick=()=>{if($('v751CampEnable').disabled||v751CampPermission())return;try{
 const h=$('v751Hours').valueAsNumber,b=$('v751Protect').checked?$('v751Threshold').valueAsNumber:null,cap=$('v751Capacity').valueAsNumber,power=$('v751Load').valueAsNumber;
 if(!Number.isFinite(h)||h<1/60||h>24||b!==null&&(!Number.isFinite(b)||b<0||b>100)||!Number.isFinite(cap)||cap<1||cap>200||!Number.isFinite(power)||power<.1||power>20)throw new Error('invalid_settings');
 $('hours').value=h;$('protect').checked=b!==null;$('threshold').value=b??30;$('scCapacity').value=cap;$('scCapacity').dispatchEvent(new Event('input',{bubbles:true}));$('scLoad').value=power;$('scLoad').dispatchEvent(new Event('input',{bubbles:true}));
 return v751StartCamp({totalMinutes:h*60,minBatteryPercent:b,capacityKwh:cap,powerKw:power,confirmedParked:true,startClimateIfOff:true},true);
 }catch(e){text('v751CampHint',msg(e.message));}};
$('v751Parked').onchange=$('v751Protect').onchange=v751RenderCamp;
$('v751CampClose').onclick=$('v751CampDone').onclick=()=>$('v751CampModal').close();
$('v751CampDetails').onclick=()=>{$('v751CampModal').close();$('tab-camper').click();};
$('v751CampModal').addEventListener('close',()=>{clearTimeout(v751CampCloseTimer);v751CampCloseTimer=null;});

// V7.7.1: return promptly after iframe navigation settles, not proof of official logout.
const v764OfficialLogout='https://group.identity.vwgroup.io/v2/logout?federated';
let v764LogoutBusy=false,v770LogoutTimer=null,v771LogoutReturnTimer=null;
const v770LogoutGraceMs=15000,v771LogoutSettleMs=1500;
function v770ClearLogoutFrame(){clearTimeout(v770LogoutTimer);clearTimeout(v771LogoutReturnTimer);v770LogoutTimer=v771LogoutReturnTimer=null;$('v770LogoutFrameHost').replaceChildren();$('v770LogoutFrameHost').hidden=true;}
function v764ShowLogout(){const d=$('v764Logout');if(d.open)return;v770ClearLogoutFrame();text('v764LogoutStatus','將登出本機授權及 Audi 官方瀏覽器。VIN 與歷史紀錄會保留。');$('v764LogoutCancel').hidden=$('v764LogoutConfirm').hidden=false;$('v764LogoutProgress').hidden=$('v764LogoutOpen').hidden=$('v764LogoutDone').hidden=true;d.showModal();}
function v764FinishLogout(){v770ClearLogoutFrame();v764LogoutBusy=false;$('v764Logout').close();previousAccountState=null;render();text('accountMessage','本機已登出。若 Audi 官方登入狀態仍存在，請使用下方同頁官方登出連結，再返回本頁。');}
function v770StartOfficial(){
 v770ClearLogoutFrame();const host=$('v770LogoutFrameHost');const frame=document.createElement('iframe');
 frame.id='v770OfficialLogoutFrame';frame.title='Audi 官方登出頁面';frame.setAttribute('aria-hidden','true');frame.tabIndex=-1;frame.setAttribute('sandbox','allow-scripts allow-same-origin allow-forms');frame.referrerPolicy='no-referrer';frame.src=v764OfficialLogout;
 // Cross-origin content (including the text OK) cannot be read. Even a blocked navigation can fire load.
 // A short quiet period after load is a UI convenience only. The login page keeps the official retry link.
 frame.addEventListener('load',()=>{
  if(!v764LogoutBusy||!$('v764Logout').open||!host.contains(frame))return;
  clearTimeout(v771LogoutReturnTimer);
  text('v764LogoutStatus','官方頁面載入已結束，即將返回登入畫面。');
  $('v764LogoutProgress').hidden=true;
  v771LogoutReturnTimer=setTimeout(v764FinishLogout,v771LogoutSettleMs);
 });
 host.hidden=false;host.append(frame);$('v764LogoutOpen').hidden=$('v764LogoutDone').hidden=false;
 text('v764LogoutStatus','本機已登出，正在載入 Audi 官方登出頁面……');
 v770LogoutTimer=setTimeout(()=>{
  if(!v764LogoutBusy||!$('v764Logout').open||!host.contains(frame))return;
  if(v771LogoutReturnTimer!==null)return;
  $('v764LogoutProgress').hidden=true;
  text('v764LogoutStatus','官方頁面尚未回應。可選擇同頁官方登出，或返回登入畫面。');
 },v770LogoutGraceMs);
}
$('v764LogoutCancel').onclick=()=>{if(!v764LogoutBusy)$('v764Logout').close();};$('v764Logout').addEventListener('cancel',e=>{if(v764LogoutBusy)e.preventDefault();});
$('v764Logout').addEventListener('close',()=>{if(!$('v764Logout').open)v770ClearLogoutFrame();});
$('v764LogoutConfirm').onclick=async()=>{
 if(v764LogoutBusy||waiting||!v772TokenReady()||status.busy||status.camper.active)return;
 v764LogoutBusy=true;waiting=true;$('v764LogoutCancel').hidden=$('v764LogoutConfirm').hidden=true;$('v764LogoutProgress').hidden=false;text('v764LogoutStatus','正在登出本機授權……');render();
 try{const logoutResult=await api('/api/account/logout',{confirmed:true});if(logoutResult.loggedOut!==true)throw new Error('operation_failed');}
 catch(e){text('v764LogoutStatus','本機登出未確認：'+msg(e.message));$('v764LogoutCancel').hidden=$('v764LogoutConfirm').hidden=false;$('v764LogoutProgress').hidden=true;v764LogoutBusy=false;waiting=false;render();return;}
 try{
  if(updatePromise)await updatePromise;
  await update();
  authState={...authState,hasTokens:false,blocked:false,displayName:null};accessPinConfigured=false;v772PinAcceptedSession=false;if($('v772PinDialog').open)$('v772PinDialog').close();previousAccountState=null;showMessage('');text('accountMessage','');
  v770StartOfficial();
 }catch(e){v770ClearLogoutFrame();$('v764LogoutProgress').hidden=true;$('v764LogoutOpen').hidden=$('v764LogoutDone').hidden=false;text('v764LogoutStatus','本機已登出，無法載入官方登出頁面。請選擇同頁官方登出，或返回登入畫面。');}
 finally{waiting=false;render();}
};
$('v764LogoutOpen').onclick=()=>{v770ClearLogoutFrame();window.location.assign(v764OfficialLogout);};
$('v764LogoutDone').onclick=v764FinishLogout;
