'use strict';
(()=>{
 const panel=$('diagnostics');let report=null,generation=0,visible=false,wasReady=false,probing=false,rawBusy=false;
 const stateText={not_attempted:'未執行',authorization_required:'授權待確認',access_denied:'拒絕存取',rate_limited:'額度限制',not_available:'暫無此服務',returned:'有回報',partial_error:'部分錯誤',not_returned:'未回報',read_deadline:'讀取逾時',network_error:'網路異常',service_unavailable:'服務暫不可用',request_rejected:'請求遭拒',invalid_response:'回應無法解析',response_too_large:'回應過大',mapped:'已解析輸出',declared:'已定義但未輸出',unknown:'尚未定義',metadata:'中繼資料',redacted:'已遮蔽'};
 const el=(tag,cls,value)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(value!==undefined)e.textContent=value;return e;};
 const list=(v)=>Array.isArray(v)?v:[];
 const ready=()=>status?.mode==='live'&&status.vehicleConfigured&&authState.hasTokens&&!authState.blocked;
 function clear(){generation++;report=null;$('diagContent').hidden=true;for(const id of ['diagSummary','diagRequests','diagJobs','diagFields','diagJson','diagDrive','diagAccess','diagCommands','diagProbeJobs','diagProbeDiff','diagCaps','diagCapCount','diagAccessRequests'])$(id)?.replaceChildren();$('diagReload').disabled=false;renderRaw(null);}
 function row(values){const tr=el('tr');for(const v of values)tr.append(el('td','',String(v??'—')));return tr;}
 function renderFields(){if(!report)return;const filter=$('diagFilter').value,search=$('diagSearch').value.trim().toLowerCase();const all=list(report.fields).filter(f=>(filter==='all'||f.coverage===filter)&&String(f.path).toLowerCase().includes(search));$('diagFields').replaceChildren(...all.slice(0,500).map(f=>row([f.path,f.type,stateText[f.coverage]||f.coverage])));text('diagCount',`符合 ${all.length} 筆欄位路徑${all.length>500?'，僅顯示前 500 筆；匯出含所有已保留項目':''}。`);}
 function renderDeep(){
  const probes=report?.driveProbes||{},on=probes.on,off=probes.off;
  const capSource=report?.accessEvidence?.userCapabilitiesReturned?report:(on?.report?.accessEvidence?.userCapabilitiesReturned?on.report:off?.report);
  const caps=list(capSource?.capabilities),known=caps.filter(c=>c.service).length;
  text('diagCapCount',caps.length?`已保留 ${caps.length} 項，其中 ${known} 項代號符合安全白名單；其餘代號遮蔽。`:'尚未回報服務能力；請讀取車況或擷取快照。');
  $('diagCaps').replaceChildren(...caps.map(c=>row([c.index+1,c.service||'未辨識／已遮蔽',list(c.status).join(', ')||'—',c.userDisablingAllowed===true?'是':c.userDisablingAllowed===false?'否':'—'])));
  $('diagAccessRequests').textContent=JSON.stringify({latest:list(report?.accessRequests),on:list(on?.report?.accessRequests),off:list(off?.report?.accessRequests)},null,2);
  const jobs=[...new Set([...list(on?.jobs),...list(off?.jobs)].map(j=>j.job))];
  const describe=j=>j?`${stateText[j.result]||j.result} · HTTP ${j.httpStatus??'—'}${j.errorCode?' · '+j.errorCode:''}`:'—';
  $('diagProbeJobs').replaceChildren(...jobs.map(j=>row([j,describe(list(on?.jobs).find(x=>x.job===j)),describe(list(off?.jobs).find(x=>x.job===j))])));
  if(!probing)text('diagProbeStatus',`ON：${on?.at?date(on.at):'尚未擷取'}；OFF：${off?.at?date(off.at):'尚未擷取'}`);
  const a=on?.report?.driveEvidence||{},b=off?.report?.driveEvidence||{};
  const keys=[...new Set([...Object.keys(a),...Object.keys(b)])].sort(),candidate=keys.filter(k=>!k.endsWith('Timestamp'));
  const paths=r=>new Set(list(r?.fields).filter(f=>/\/(readiness|ignition|parkingBrake)\//.test(f.path)&&f.coverage!=='redacted').map(f=>f.path));
  const ap=paths(on?.report),bp=paths(off?.report);
  $('diagProbeDiff').textContent=JSON.stringify({note:!on||!off?'需要兩份快照才能比對。':'候選值不等同已驗證電門狀態。',onEvidence:a,offEvidence:b,changed:on&&off?candidate.filter(k=>Object.hasOwn(a,k)&&Object.hasOwn(b,k)&&JSON.stringify(a[k])!==JSON.stringify(b[k])).map(k=>({path:k,on:a[k],off:b[k]})):[],onlyOn:on&&off?[...ap].filter(k=>!bp.has(k)):[],onlyOff:on&&off?[...bp].filter(k=>!ap.has(k)):[]},null,2);
 }
 async function capture(label){
  if(probing||!ready()||panel.hidden||status.busy)return;
  if(!window.confirm(`已安全停妥並確認電門 ${label.toUpperCase()}？本次最多 5 個唯讀請求，不會喚醒或控制車輛。`))return;
  probing=true;const gen=generation;for(const id of ['diagProbeOn','diagProbeOff','diagReload'])$(id).disabled=true;
  text('diagProbeStatus','正在擷取 '+label.toUpperCase()+' 快照…');
  try{const data=await api('/api/diagnostics/drive-probe',{label,confirmed:true},55000);if(gen!==generation||!ready()||panel.hidden)return;report={...(report||{}),driveProbes:data.driveProbes||{}};probing=false;render();if(data.rawCapture)renderRaw(data.rawCapture);}
  catch(e){if(gen===generation)text('diagProbeStatus',e.message==='probe_cooldown'?'請間隔至少 15 秒再擷取。':'擷取未完成：'+msg(e.message));}
  finally{probing=false;for(const id of ['diagProbeOn','diagProbeOff','diagReload'])$(id).disabled=false;}
 }
 function render(){const jobs=list(report.jobs),fields=list(report.fields),requests=list(report.requests);const counts=[['有回報 Jobs',jobs.filter(j=>j.result==='returned').length+' / '+jobs.length],['部分錯誤／未回報',jobs.filter(j=>j.result!=='returned').length],['尚未定義欄位',fields.filter(f=>f.coverage==='unknown').length],['已解析欄位路徑',fields.filter(f=>f.coverage==='mapped').length]];$('diagSummary').replaceChildren(...counts.map(([k,v])=>{const d=el('div','diag-stat');d.append(el('small','',k),el('strong','',v));return d;}));$('diagRequests').replaceChildren(...requests.map(r=>row([r.source,r.httpStatus,stateText[r.result]||r.result,Object.entries(r.quotaHeaders||{}).map(([k,v])=>k+': '+v).join('\n')||'未回報'])));$('diagJobs').replaceChildren(...jobs.map(j=>{const d=el('div','diag-job');d.dataset.result=j.result;d.append(el('strong','',j.name),el('small','',stateText[j.result]||j.result));return d;}));$('diagCommands').textContent=list(report.commands).length?JSON.stringify(report.commands,null,2):'尚無遠端指令紀錄。';$('diagJson').textContent=JSON.stringify(report.structure||{},null,2);$('diagDrive').textContent=Object.keys(report.driveEvidence||{}).length?JSON.stringify(report.driveEvidence,null,2):'此回應未提供可比對的候選欄位。';if($('diagAccess'))$('diagAccess').textContent=report.accessEvidence?JSON.stringify(report.accessEvidence,null,2):'尚無門鎖能力診斷。請讀取一次車況。';renderFields();renderDeep();$('diagContent').hidden=false;text('diagStatus',(report.capturedAt?'最近完整讀取流程：'+date(report.capturedAt):'尚無完整車況診斷；下方為指令紀錄')+(report.truncated?' · 資料過多，已限制保留範圍。':' · 僅讀取本機診斷。'));}
 async function load(){clear();const gen=generation;if(!status){text('diagStatus','等待本機服務。');return;}if(!ready()){text('diagStatus',status.mode==='simulation'?'模擬模式不提供 Audi API 原始回應。':'請先完成 Audi 授權。');return;}$('diagReload').disabled=true;text('diagStatus','正在載入本機診斷…');try{const data=await api('/api/diagnostics',{},15000);if(gen!==generation||panel.hidden||!ready())return;if(!data.report&&!list(data.commands).length&&!data.batteryHealthProbe&&!Object.keys(data.driveProbes||{}).length){text('diagStatus','尚無本次服務的診斷資料，可直接擷取唯讀電門快照。');}report={...(data.report||{}),commands:list(data.commands),batteryHealthProbe:data.batteryHealthProbe??null,driveProbes:data.driveProbes||{}};render();renderRaw(data.rawCapture);}catch(e){if(gen===generation)text('diagStatus','無法取得本機診斷：'+msg(e.message)+'。請稍後按更新。');}finally{if(gen===generation)$('diagReload').disabled=false;}}
 function renderRaw(s){if(!$('diagRawStatus'))return;const reasons={user_stopped:'已停止',capacity_limit:'已達容量上限，停止擷取'};text('diagRawStatus',s?`${s.active?'擷取中':reasons[s.stopReason]||'未擷取'} · ${s.count??0} 筆 · ${s.bytes??0} bytes`:'尚未擷取。');}
 async function rawAction(action){
  if(rawBusy||probing||!ready()||panel.hidden)return;
  const prompts={start:'開始新的完整原始資料擷取？將清除前次紀錄。原始回應可能含 VIN、位置及個資，僅限本機使用。',export:'匯出未遮蔽的原始 API 回應？請勿直接分享或上傳，先檢查個資與機密內容。',clear:'清除原始資料擷取紀錄？'};
  if(prompts[action]&&!window.confirm(prompts[action]))return;
  rawBusy=true;const gen=generation;const ids=['diagRawStart','diagRawStop','diagRawExport','diagRawClear'];ids.forEach(id=>$(id).disabled=true);
  try{const data=await api('/api/diagnostics/raw',{action,confirmed:true},60000);if(gen!==generation||!ready()||panel.hidden)return;
   if(action==='export'){if(!Array.isArray(data.responses))throw new Error('invalid_response');const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=el('a');a.href=url;a.download='audi-api-raw-private.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);renderRaw(data.capture);}
   else renderRaw(data.rawCapture);
  }catch(e){if(gen===generation)text('diagRawStatus','原始資料操作未完成：'+msg(e.message));}
  finally{rawBusy=false;ids.forEach(id=>$(id).disabled=false);}
 }
 for(const [id,action] of [['diagRawStart','start'],['diagRawStop','stop'],['diagRawExport','export'],['diagRawClear','clear']])$(id)?.addEventListener('click',()=>rawAction(action));
 function sync(){const next=!panel.hidden,r=!!ready();if(!next&&visible)clear();if(next&&(!visible||r!==wasReady))void load();visible=next;wasReady=r;}
 $('diagProbeOn').addEventListener('click',()=>capture('on'));$('diagProbeOff').addEventListener('click',()=>capture('off'));$('diagReload').addEventListener('click',()=>{if(!probing)void load();});$('diagFilter').addEventListener('change',renderFields);$('diagSearch').addEventListener('input',renderFields);
 $('diagExport').addEventListener('click',()=>{if(!report||!ready()||panel.hidden)return;const blob=new Blob([JSON.stringify(report,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=el('a');a.href=url;a.download='audi-api-diagnostics.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);});
 new MutationObserver(sync).observe(panel,{attributes:true,attributeFilter:['hidden']});new MutationObserver(sync).observe($('auth'),{childList:true,subtree:true,characterData:true});sync();
})();
