/* V7.3.1: fixed requested direction, server preflight, five-second result, post-close refresh. */
(()=>{'use strict';
 const ids=['v713LockCockpit','v713LockGuard'],results=['v713LockCockpitResult','v713LockGuardResult'];
 let sending=false;
 const modal=$('v729AccessProgress'),actionButton=$('v729AccessAction'),closeButton=$('v729AccessClose');
 let accessFlow=null,closeTimer=null;
 let refreshNotice='';
 const pairs=ids.map(id=>{const button=$(id);button.addEventListener('click',beginAccess);return button;});
 function reportedLock(fields){
  const rows=fields.filter(f=>f.id==='door_lock'),times=rows.map(f=>Date.parse(f.capturedAt)).filter(Number.isFinite);
  if(!times.length)return null;const latest=Math.max(...times),same=rows.filter(f=>Date.parse(f.capturedAt)===latest);
  if(latest>Date.now()||same.some(f=>f.quality!=='ok')||new Set(same.map(f=>f.display)).size!==1)return null;
  const value=same[0].display;if(!['已上鎖','未上鎖'].includes(value))return null;
  return {locked:value==='已上鎖',stamp:same[0].capturedAt};
 }
 function iconButton(b,action,label){
  const path=action==='unlock'?'M8 10V7a4 4 0 0 1 7.5-2':action==='lock'?'M8 10V7a4 4 0 0 1 8 0v3':'M4 11a8 8 0 1 1 2 6M4 11V4m0 7h7';
  b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(action==='check'?'<path d="'+path+'"/>':'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="'+path+'"/>')+'</svg><span></span>';
  b.querySelector('span').textContent=label;b.dataset.action=action;b.setAttribute('aria-label',label);
 }
 function model(){
  const sim=status?.mode==='simulation',authorized=sim||accountReady();
  const lock=buildVehicleAccessState(authorized?snapshot?.fields??[]:[]).lock;
  const observation=status?.observation??snapshot?.observation,drive=driveModel(observation,authorized).state;
  const mode=sim?status?.lockControlMode==='simulation':status?.lockControlMode==='cariad',pin=sim?accessDemoConfigured:accessPinConfigured;
  const running=observation?.driveState==='on'||drive==='on',pending=sending||status?.busy&&['preflight','waking','wake_confirming','wake_cooldown_rechecking','wake_rechecking','authorizing','submitting','confirming','reconciling','running'].includes(status?.lockCommand?.result);
  const allowed=!!(mode&&authorized&&pin&&status.vehicleConfigured&&status.controlsEnabled&&!running&&(!sim||drive==='off'&&!status.recoveryRequired)&&!status.busy&&!status.camper?.active&&!waiting&&!operation&&!manualClimatePending&&!climateDialogPending&&!pending);
  return {sim,authorized,lock,mode,pin,running,pending,allowed};
 }
 function render(){
  if(!status)return;
  const m=model(),progress=m.authorized?status.lockCommand:null;
  let detail=!m.authorized?'請先完成 Audi 授權':!m.mode?'門鎖控制未啟用，請使用 myAudi':!m.pin?'請先至帳號選單設定 '+(m.sim?'模擬驗證碼':'S-PIN'):!status.vehicleConfigured||!status.controlsEnabled?'控制尚未啟用':m.running?'車輛運作中，請先熄火':status.camper?.active?'智慧露營運作中':m.sim?'僅離線模擬，不操作實車':'操作前先讀取車況；請確認車輛停妥、熄火且無人或寵物。';
  if(accessFlow?.phase==='refreshing')detail='正在重新讀取完整車況…';
  else if(m.pending)detail='門鎖指令處理中…';
  else if(m.authorized&&progress?.result==='unconfirmed')detail='前次結果未確認，請先用 myAudi 核對，勿連續重送。';
  else if(m.authorized&&progress?.result==='vehicle_confirmed')detail='實車門鎖已確認：'+(progress.action==='lock'?'上鎖':'解鎖');
  else if(m.authorized&&progress?.result==='simulation_confirmed')detail='離線模擬：'+(progress.action==='lock'?'上鎖':'解鎖')+'完成（非實車）';
  else if(m.authorized&&progress?.result==='failed')detail='門鎖操作未完成：'+msg(progress.error);
  if(!m.pending&&m.authorized&&['already_locked','already_unlocked'].includes(progress?.result))detail='Audi 最近回報：'+(progress.result==='already_locked'?'已上鎖':'未上鎖')+'，未重複送出指令。';
  if(!m.pending&&m.authorized&&['failed','partial','different'].includes(progress?.refreshState))detail+=' 車況刷新'+(progress.refreshState==='failed'?'失敗':progress.refreshState==='different'?'與目標不同':'部分完成')+'，請核對 myAudi。';
  if(!m.pending&&refreshNotice)detail=refreshNotice;
  for(const [i,b] of pairs.entries()){
   const r=m.authorized?reportedLock(snapshot?.fields??[]):null,action=r?(r.locked?'unlock':'lock'):'check';
   iconButton(b,action,m.pending?'處理中…':action==='unlock'?'解鎖':action==='lock'?'上鎖':'讀取門鎖狀態');b.disabled=!m.allowed;b.setAttribute('aria-busy',String(m.pending));
   $(results[i]).textContent=detail;
   if(i===1)b.title=detail;if(i===0){b.dataset.lockState=r?(m.lock.fresh?(r.locked?'locked':'unlocked'):'stale'):'unknown';b.title='中央門鎖：'+m.lock.label+' · '+detail;b.setAttribute('aria-description',b.title);}
   const hint=$(results[i]+'ClimateHint');if(hint){const f=m.authorized&&!m.sim?latestField(snapshot?.fields??[],'climatizationAtUnlock'):null;const value=f?.quality==='ok'?String(f.display??''):'';const enabled=['啟用','已啟用','開啟','已開啟','開','是','true'].includes(value),disabled=['關閉','已關閉','停用','已停用','未啟用','關','否','false'].includes(value);const stamp=Date.parse(f?.capturedAt),fresh=Number.isFinite(stamp)&&stamp<=Date.now()&&Date.now()-stamp<=1800000;
    hint.hidden=!m.authorized||m.sim;hint.textContent=enabled?'車端「解鎖時啟動空調」：啟用'+(fresh?'':'（較舊）')+'。如不希望自動開空調，請在 myAudi 或車機關閉此設定。':disabled?'車端「解鎖時啟動空調」：停用'+(fresh?'':'（較舊）')+'。解鎖不會由本程式啟動空調。':'解鎖僅送出門鎖指令；如車輛自動啟動空調，請檢查 myAudi 或車機的「解鎖時啟動空調」設定。';hint.dataset.state=enabled?'warn':'normal';}

  }
  const evidence=$('v783ActivityEvidence');if(evidence){evidence.hidden=!m.authorized||m.sim;if(!evidence.hidden){const fields=snapshot?.fields??[],brake=fields.find(f=>f.id==='parking_brake'),parking=fields.find(f=>f.id==='parking_http'),bt=Date.parse(brake?.capturedAt),pt=Date.parse(parking?.capturedAt),now=Date.now();const recent=t=>Number.isFinite(t)&&t<=now&&now-t<=180000;const brakeLabel=brake?.quality==='ok'?brake.display+(recent(bt)?'':'（舊回報／時間未知）'):'未知';const parkLabel=parking?.number===204?(recent(pt)?'HTTP 204（活動線索，非電門確認）':'HTTP 204（舊查詢）'):parking?.number===200?(recent(pt)?'HTTP 200（有回應，非熄火證明）':'HTTP 200（舊查詢）'):'未知';evidence.textContent='電子駐車煞車：'+brakeLabel+' · 停車位置：'+parkLabel;}}
  $('v713LockGuardState').textContent=m.lock.label;const lastLock=$('v764LockTime'),lockReport=m.authorized?reportedLock(snapshot?.fields??[]):null;if(!m.authorized){lastLock.textContent='上次上鎖回報：—';delete lastLock.dataset.at;}else {const confirmed=progress?.action==='lock'&&['vehicle_confirmed','simulation_confirmed'].includes(progress.result)&&progress.at;const at=confirmed?progress.at:lockReport?.locked?lockReport.stamp:null;if(at&&(!lastLock.dataset.at||Date.parse(at)>=Date.parse(lastLock.dataset.at))){lastLock.dataset.at=at;lastLock.textContent=(confirmed?'上鎖確認時間：':'上次上鎖回報：')+date(at);}}const badge=$('v716PinBadge');badge.hidden=!(m.sim?accessDemoConfigured:m.authorized&&accessPinConfigured);
 }
 function display(stage,detail='',state='pending'){
  modal.dataset.phase=state;
  const verb=accessFlow?.action==='lock'?'上鎖':accessFlow?.action==='unlock'?'解鎖':'確認';
  let note='正在等待車端回應與確認。';
  if(state==='pending'){
   if(stage.includes('喚醒')||stage==='正在等待門鎖新回報'){stage='正在連線至車輛……';note='正在確認車況，請稍候。';if(detail.includes('不重複喚醒'))note='正在重新讀取車況，不會重複喚醒車輛。';}
   else if(stage.includes('重新確認')){stage='正在確認車況……';note='正在讀取最新門鎖狀態。';}
   else if(stage.includes('更新車況')||stage.includes('重新讀取車況')){stage='正在更新車況……';note='正在讀取最新門鎖狀態。';}
   else if(stage==='正在確認車端門鎖'){stage='正在'+verb+'車門……';}
   else {stage='呼叫遠端伺服器……';}
  }else note='車況以 Audi 最新回報為準。';
  if(state==='pending'&&accessFlow?.phase==='writing')note+=' 本次操作最長 60 秒。';
  $('v729AccessNote').textContent=note;
  $('v729AccessState').textContent=stage;$('v729AccessDetail').textContent=detail;
  $('v729AccessIcon').dataset.state=state;$('v729AccessIcon').textContent=state==='success'?'✓':state==='failed'||state==='unknown'?'!':'';
  $('v729AccessBar').hidden=state!=='pending';actionButton.hidden=true;const background=state==='pending'&&accessFlow?.phase==='writing'&&Date.now()-accessFlow.started>=30000;closeButton.hidden=state==='pending'&&!background;closeButton.textContent=state==='pending'?'關閉視窗，背景確認':'關閉並重新讀取車況';if(background)$('v729AccessNote').textContent+=' 可關閉視窗，繼續確認；請勿重送。';
 }
 function syncProgress(){if(accessFlow?.phase!=='writing')return;const p=status?.lockCommand;if(status?.operationId!==accessFlow.id||!p||p.action!==accessFlow.action)return;
  if(p.refreshState==='reading'){display(['vehicle_confirmed','simulation_confirmed'].includes(p.result)?'門鎖已確認，正在更新車況':'正在重新讀取車況','更新車端回報，不重送門鎖指令。');return;}
  const labels={wake_cooldown_rechecking:'近期已喚醒，重新讀取門鎖',waking:'正在喚醒車輛',wake_confirming:'正在等待門鎖新回報',wake_rechecking:'正在重新確認門鎖狀態',preflight:'正在讀取門鎖狀態',authorizing:'正在準備 S-PIN 授權',submitting:'正在送出門鎖指令',confirming:'正在確認車端門鎖'};
  if(labels[p.result])display(labels[p.result],p.result==='wake_cooldown_rechecking'?'本次不重複喚醒；正在重新讀取有效門鎖回報。':['waking','wake_confirming','wake_cooldown_rechecking','wake_rechecking'].includes(p.result)?'只送出一次喚醒請求，等待門鎖新回報；尚未送出 S-PIN 或門鎖指令。':p.result==='confirming'?'等待 Audi 原廠及車端回報。':'使用本機安全保存的 S-PIN；不會顯示驗證碼。');
 }
 async function runTracked(path,extra,kind){
  const id=newId();accessFlow.id=id;let op;const until=Date.now()+(kind==='read'?70000:65000);
  try{op=await api(path,{requestId:id,...extra},15000);if(op.id!==id||op.command!==kind)throw new Error('operation_mismatch');if(['succeeded','failed','outcome_unknown'].includes(op.state))return op;}
  catch(e){if([400,401,403,409,415,422].includes(e.httpStatus))throw e;/* lost response: query original ID only */}
  while(Date.now()<until){
   try{op=await api('/api/operations/'+encodeURIComponent(id),undefined,Math.max(1,Math.min(5000,until-Date.now())));if(op.id!==id||op.command!==kind)throw new Error('operation_mismatch');
    if(['succeeded','failed','outcome_unknown'].includes(op.state))return op;
   }catch(e){if(e.message==='operation_mismatch')throw e;}
   if(Date.now()<until){try{applyStatusResponse(await api('/api/status',undefined,Math.max(1,Math.min(2500,until-Date.now()))));render();syncProgress();}catch{}}
   if(Date.now()<until)await new Promise(r=>setTimeout(r,Math.min(1000,until-Date.now())));
  }throw new Error('門鎖操作結果尚未確認，請先查看 myAudi，勿重送。');
 }
 async function reloadStatus(){applyStatusResponse(await api('/api/status',undefined,10000));render();}
 function release(){sending=false;waiting=false;accessFlow=null;window.renderAllAfterAccess?.();render();}
 function finish(title,detail,state){
  accessFlow.phase='done';accessFlow.result=title+'；'+detail;display(title,detail+' 5 秒後自動關閉，接著重新讀取車況。',state);showMessage(accessFlow.result);
  clearTimeout(closeTimer);if(!modal.open){void refreshAfterAccess();return;}closeTimer=setTimeout(()=>{if(modal.open&&accessFlow?.phase==='done')modal.close();},5000);
 }
 async function beginAccess(event){
  if(!model().allowed||modal.open||accessFlow)return;
  const action=event.currentTarget.dataset.action; // Preserve the exact requested direction, never invert it.
  $('v729AccessTitle').textContent=action==='lock'?'遠端上鎖車門':action==='unlock'?'遠端解鎖車門':'讀取車門狀態';
  refreshNotice='';sending=true;waiting=true;accessFlow={phase:action==='check'?'reading':'writing',action,id:null,started:Date.now()};render();modal.showModal();
  display('正在讀取車況','先確認中央門鎖狀態；若已符合要求，不會使用 S-PIN 或送出門鎖指令。');
  if(action==='check'){
   try{const op=await runTracked('/api/vehicle/read',{},'read');if(op.state!=='succeeded')throw new Error(op.error||'status_unavailable');await reloadStatus();
    const r=reportedLock(snapshot?.fields??[]);if(!r)throw new Error('lock_state_stale');
    finish('Audi 最近回報：'+(r.locked?'已上鎖':'未上鎖'),'本次只讀取車況，未送出門鎖指令。','success');
   }catch(e){finish('無法確認門鎖狀態',msg(e.message),'failed');}return;
  }
  if(!['lock','unlock'].includes(action)){finish('無法辨識操作','未送出指令。','failed');return;}
  try{
   const op=await runTracked('/api/access/'+action,{confirmedParked:status?.mode==='simulation'},action);
   const label=action==='lock'?'上鎖':'解鎖';
   if(op.state==='succeeded'){
    const noop=op.result===(action==='lock'?'already_locked':'already_unlocked');
    if(noop)finish(action==='lock'?'車子已上鎖':'車子已解鎖','依 Audi 最近回報，無需重複操作；未執行 S-PIN 驗證或門鎖寫入。','success');
    else if(op.result==='vehicle_confirmed'||op.result==='simulation_confirmed')finish(op.result==='simulation_confirmed'?'離線模擬'+label+'完成':'已成功'+label,'已取得'+(op.result==='simulation_confirmed'?'模擬':'車端')+'確認。','success');
    else finish('門鎖結果尚未確認','未取得明確車端確認，請核對 myAudi。','unknown');
   }else if(String(op.error??'').split('|')[0]==='vehicle_running')finish('電門尚未熄火','請關閉車輛電門後，再進行遠端門鎖操作。','failed');
   else finish(op.state==='outcome_unknown'?'車門狀態尚未確認':'門鎖操作未完成',msg(op.error||'operation_failed'),(op.state==='outcome_unknown'?'unknown':'failed'));
  }catch(e){finish('門鎖操作未確認',msg(e.message),'unknown');}
 }
 modal.addEventListener('cancel',e=>e.preventDefault());
 closeButton.onclick=()=>{if(accessFlow?.phase==='done'){modal.close();return;}if(accessFlow?.phase==='writing'&&Date.now()-accessFlow.started>=30000){modal.close();showMessage('門鎖仍在確認中，請勿重送。');}};
 async function refreshAfterAccess(){
  clearTimeout(closeTimer);if(accessFlow?.phase!=='done')return;
  const result=accessFlow.result;accessFlow.phase='refreshing';showMessage(result+' 正在重新讀取車況…');render();
  try{
   const op=await runTracked('/api/vehicle/read',{},'read');if(op.state!=='succeeded')throw new Error(op.error||'status_unavailable');
   await reloadStatus();
   if(!snapshot?.savedAt||!op.createdAt||Date.parse(snapshot.savedAt)<Date.parse(op.createdAt))throw new Error('status_unavailable');
   const r=reportedLock(snapshot?.fields??[]),different=accessFlow.action!=='check'&&r&&r.locked!==(accessFlow.action==='lock');
   refreshNotice=result+(different?' 最新門鎖回報與要求不同，請核對 myAudi。':!r?' 車況已讀取，但門鎖回報未知。':snapshot.complete?' 車況已更新。':' 車況已更新（部分回報）。');
  }catch(e){refreshNotice=result+' 車況刷新未完成：'+msg(e.message)+'；請手動讀取，不要重送門鎖指令。';}
  finally{showMessage(refreshNotice);release();}
 }
 modal.addEventListener('close',()=>{if(accessFlow?.phase==='done')void refreshAfterAccess();});
 // Credential settings use a separate dialog; never populate the password from the server.
 const settings=$('v714PinSettings'),input=$('v714PinInput'),consent=$('v714PinConsent');
 const save=$('v714PinSave'),remove=$('v714PinRemove'),note=$('v714PinNotice'),message=$('v714PinMessage');
 let config=null,working=false,generation=0;
 function controls(){const sim=status?.mode==='simulation';const valid=sim?input.value==='1234':/^[0-9]{4}$/.test(input.value);
  input.disabled=consent.disabled=working||!config?.canSave;
  save.disabled=working||!config?.canSave||!valid||!consent.checked;
  remove.disabled=working||!config?.configured;
 }
 function displayConfig(){const sim=status?.mode==='simulation';
  $('v714PinLabel').textContent=sim?'模擬驗證碼（1234）':'S-PIN（4 位數）';
  note.textContent=sim?'僅儲存模擬啟用狀態，不儲存真正的 PIN。請勿輸入實車 S-PIN。':'Windows DPAPI 加密保存，綁定本次 Audi 授權；實車門鎖需 Audi 原廠授權，每次操作仍由原廠驗證。重新登入時需重新設定。';
  $('v714PinStatus').textContent=config?(config.configured?'已設定完成（●●●●）':config.canSave?'尚未設定':'目前無法設定（需 Windows 與有效 Audi 授權）'):'讀取設定中…';controls();
 }
 async function openSettings(){if(!status||settings.open||working)return;$('accountMenu').open=false;config=null;input.value='';consent.checked=false;message.textContent='';delete message.dataset.state;working=true;const g=++generation;settings.showModal();displayConfig();
  try{const r=await api('/api/access-settings/status',{confirmed:true});if(g===generation&&settings.open)config=r;}
  catch(e){if(g===generation)message.textContent=msg(e.message);}
  finally{working=false;if(g===generation&&settings.open){displayConfig();if(!config)$('v714PinStatus').textContent='無法讀取設定，請關閉後重試。';}}
 }
 async function changeSettings(action){if(working||!config||action==='save'&&save.disabled||action==='remove'&&remove.disabled)return;
  if(action==='remove'&&!confirm('確定移除本機 S-PIN 設定？'))return;
  const g=generation,body=action==='save'?{pin:input.value,confirmed:true}:{confirmed:true};
  input.value='';consent.checked=false;working=true;controls();
  try{
   const r=await api('/api/access-settings/'+action,body);delete body.pin;
   if(g===generation&&settings.open){
    config={...config,configured:r.configured===true};displayConfig();
    if(action==='save'&&r.configured===true){
     if(status?.mode==='simulation')accessDemoConfigured=true;else accessPinConfigured=true;
     message.textContent='設定完成';message.dataset.state='success';render();
     await new Promise(resolve=>setTimeout(resolve,1400));
     if(g===generation&&settings.open){settings.close();showMessage('S-PIN 已設定完成');}
    }else{message.textContent=action==='remove'?'設定已移除。':'設定未完成，請重試。';message.dataset.state=action==='remove'?'success':'error';}
   }
   await update();
  }
  catch(e){if(g===generation&&settings.open){message.textContent=msg(e.message);message.dataset.state='error';}}
  finally{delete body.pin;working=false;if(g===generation&&settings.open)displayConfig();render();}
 }
 $('v714PinSettingsOpen').addEventListener('click',openSettings);$('v714PinClose').addEventListener('click',()=>settings.close());
 settings.addEventListener('close',()=>{generation++;input.value='';consent.checked=false;config=null;message.textContent='';delete message.dataset.state;controls();});
 input.addEventListener('input',controls);consent.addEventListener('change',controls);save.addEventListener('click',()=>changeSettings('save'));remove.addEventListener('click',()=>changeSettings('remove'));
 window.renderRemoteAccess=()=>{render();syncProgress();};render();
})();
