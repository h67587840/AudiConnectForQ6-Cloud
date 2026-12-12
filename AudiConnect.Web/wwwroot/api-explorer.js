'use strict';
(()=>{
 const panel=$('diagnostics');if(!$('explorerPanel'))return;
 const candidates=['userCapabilities','access','readiness','ignition','ignitionStatus','parkingBrake','state','measurements','transactionHistoryLockUnlock','b2bHvData','batteryProtection','engineType','all','parkingposition'];
 let records=[],services=[],selected=new Set(['ignition','parkingBrake','state']),controller=null,busy=false,epoch=0,visible=false,authorized=false,raw=null;
 const ready=()=>!panel.hidden&&status?.mode==='live'&&status.vehicleConfigured&&authState.hasTokens&&!authState.blocked;
 const put=(id,v)=>{$(id).textContent=v??'';};
 const node=(tag,t)=>{const e=document.createElement(tag);if(t!==undefined)e.textContent=t;return e;};
 const valid=s=>/^[A-Za-z][A-Za-z0-9]{0,63}$/.test(s);
 const parse=r=>{try{return {ok:true,value:JSON.parse(r.bodyText)};}catch{return {ok:false,value:null};}};
 const pointer=(base,key)=>base+'/'+String(key).replaceAll('~','~0').replaceAll('/','~1');
 function* flatten(value,path=''){
   if(value!==null&&typeof value==='object'&&Object.keys(value).length){for(const [k,v] of Object.entries(value))yield* flatten(v,pointer(path,k));}
   else yield [path||'/',value];
 }
 function renderCaps(){const q=$('explorerCapSearch').value.trim().toLowerCase();const actual=new Set(services);$('explorerCaps').replaceChildren(...[...new Set([...services,...candidates])].filter(x=>x.toLowerCase().includes(q)).map(x=>{const l=node('label'),c=node('input');c.type='checkbox';c.checked=selected.has(x);c.disabled=busy||!valid(x);c.addEventListener('change',()=>{c.checked?selected.add(x):selected.delete(x);});l.append(c,node('span',x+(actual.has(x)?'':' · 候選')));return l;}));put('explorerCapStatus',services.length?`已載入 ${services.length} 項原始服務名稱；能力不等於 Job 支援。`:'尚未載入服務；下方為候選 Job。');}
 function buttons(){for(const id of ['explorerRun','explorerLoad','explorerCapabilities','explorerWake','explorerRead','explorerCompare','explorerCustom','explorerMode','explorerLabel'])$(id).disabled=busy||!ready();$('explorerStop').disabled=!controller;renderCaps();}
 function reset(){epoch++;controller?.abort();controller=null;busy=false;records=[];services=[];raw=null;selected=new Set(['ignition','parkingBrake','state']);$('explorerCustom').value='';$('explorerSearch').value='';$('explorerCapSearch').value='';$('explorerResponse').replaceChildren();$('explorerTree').replaceChildren();for(const id of ['explorerBody','explorerDiff','explorerFreshness','explorerResults'])put(id,'');put('explorerStatus','尚未查詢。');buttons();}
 // Raw data remains local; no HTML injection or remote requests in the viewer.
 function showTree(parent,key,value,depth=0){
   if(value!==null&&typeof value==='object'){
     const entries=Object.entries(value),d=node('details'),summary=node('summary',`${key}: ${Array.isArray(value)?'Array':'Object'} (${entries.length})`);d.append(summary);let loaded=false;
     const populate=()=>{if(loaded||!d.open)return;loaded=true;const limit=500;for(const [k,v] of entries.slice(0,limit))showTree(d,k,v,depth+1);if(entries.length>limit)d.append(node('div',`僅展開前 ${limit} 項；搜尋或匯出可查看完整內容。`));};
     d.addEventListener('toggle',populate);parent.append(d);if(depth===0){d.open=true;populate();}
   }else{const l=node('div');l.className='explorer-leaf';l.append(node('span',key+': '),node('span',JSON.stringify(value)));parent.append(l);}
 }
 function selectedResponse(){return records[Number($('explorerResponse').value)]??null;}
 function freshness(r,p){const times=[];if(p.ok)for(const [path,value] of flatten(p.value)){if(/\/carCapturedTimestamp$/i.test(path)&&typeof value==='string'&&Number.isFinite(Date.parse(value))){const seconds=Math.round((Date.parse(r.at)-Date.parse(value))/1000);times.push(`${path}: ${date(value)} · ${seconds<0?'時間異常':seconds+' 秒前'}`);}}put('explorerFreshness',`HTTP ${r.httpStatus} · ${date(r.at)}${times.length?'\n車端回報時間（以該次 HTTP 擷取時間計算）:\n'+times.slice(0,20).join('\n')+(times.length>20?'\n其餘請查看原文。':''):' · 無 carCapturedTimestamp，不能確認資料時效。'}`);}
 function renderResponse(){const r=selectedResponse();$('explorerTree').replaceChildren();if(!r){put('explorerBody','');put('explorerFreshness','尚無原始回應。');return;}put('explorerBody',r.bodyText);const p=parse(r);freshness(r,p);if(!p.ok){$('explorerTree').append(node('div','非 JSON 或解析失敗，完整原文仍可檢視。'));return;}
   const q=$('explorerSearch').value.trim().toLowerCase();if(!q){showTree($('explorerTree'),'$',p.value);return;}let count=0;for(const [path,value] of flatten(p.value)){const v=JSON.stringify(value);if((path+' '+v).toLowerCase().includes(q)){count++;if(count<=500)$('explorerTree').append(node('div',path+' = '+v));}}$('explorerTree').prepend(node('div',`符合 ${count} 項${count>500?'（顯示前 500 項）':''}`));}
 function updateRecords(data){records=Array.isArray(data.responses)?data.responses:[];raw=data.capture;services=[];for(const r of [...records].reverse()){const p=parse(r);const c=p.value?.userCapabilities?.capabilitiesStatus?.value;if(Array.isArray(c)){services=[...new Set(c.map(x=>x?.id??x?.capabilityId).filter(x=>typeof x==='string'))];break;}}$('explorerResponse').replaceChildren(...records.map((r,i)=>{const o=node('option',`${date(r.at)} · ${r.source} · HTTP ${r.httpStatus}`);o.value=String(i);return o;}));if(records.length)$('explorerResponse').value=String(records.length-1);renderCaps();renderResponse();compare();}
 function rawState(s){raw=s??null;if($('diagRawStatus')&&s)put('diagRawStatus',`${s.active?'擷取中':s.stopReason==='capacity_limit'?'已達容量上限，停止擷取':'已停止／未擷取'} · ${s.count??0} 筆 · ${s.bytes??0} bytes`);}
 async function loadRaw(gen){const data=await api('/api/diagnostics/raw',{action:'export',confirmed:true},60000);if(gen!==epoch||!ready())return;updateRecords(data);rawState(data.capture);}
 async function load(){if(busy||!ready()||status.busy)return;if(!confirm('載入本機未遮蔽原始車況？可能含個資，僅限本人檢視。'))return;busy=true;const gen=epoch;buttons();try{await loadRaw(gen);if(gen===epoch)put('explorerStatus',`已載入 ${records.length} 筆本機原始回應。`);}catch(e){if(gen===epoch){if(e.message==='login_required'){reset();}put('explorerStatus','載入失敗：'+msg(e.message));}}finally{if(gen===epoch){busy=false;buttons();}}}
 async function run(override){if(busy||!ready()||status.busy)return;const jobs=override??[...new Set([...selected,...$('explorerCustom').value.split(',').map(x=>x.trim()).filter(Boolean)])];if(!jobs.length||jobs.length>8||jobs.some(x=>!valid(x))||(jobs.some(x=>x.toLowerCase()==='all')&&jobs.length!==1)){put('explorerStatus','每批 1～8 個合法 Job；all 必須單獨查詢。');return;}
   const label=$('explorerLabel').value,combined=$('explorerMode').value==='combined';if(combined&&jobs.includes('parkingposition')&&jobs.length>1){put('explorerStatus','parkingposition 是獨立 API，請使用獨立查詢模式。');return;}if(!confirm(`執行 ${jobs.join(', ')} 的唯讀探索？原始資料保存在本機擷取工作階段。請先開始原始資料擷取。`))return;
   busy=true;const gen=epoch,ctl=new AbortController();controller=ctl;buttons();put('explorerStatus','正在查詢…');put('explorerResults','');const timer=setTimeout(()=>ctl.abort(),65000);
   try{const data=await api('/api/diagnostics/explorer',{jobs,label,combined,confirmed:true},undefined,ctl.signal);if(gen!==epoch||!ready())return;put('explorerResults',JSON.stringify(data.results,null,2));rawState(data.rawCapture);await loadRaw(gen);if(gen===epoch)put('explorerStatus','查詢結束；請核對 HTTP、原始回應與車端時間。');}
   catch(e){if(gen===epoch)put('explorerStatus',ctl.signal.aborted?'已取消本機等待；伺服器會嘗試取消剩餘請求。已送出 GET 可能完成，稍後可載入已擷取回應。':e.message==='raw_capture_required'?'請先在下方按「開始原始資料擷取」。':e.message==='probe_cooldown'?'請至少間隔 15 秒再查詢。':'查詢未完成：'+msg(e.message));}
   finally{clearTimeout(timer);if(gen===epoch){controller=null;busy=false;buttons();}}
 }
 function compare(){const sets={on:new Map(),off:new Map()};for(const r of records){const m=/^(?:explorer|drive-probe)\/(on|off)\/selectivestatus\?jobs=(.+)$/.exec(r.source);if(m)sets[m[1]].set(m[2].split(',').sort().join(','),r);else {const p=/^(?:explorer|drive-probe)\/(on|off)\/parkingposition$/.exec(r.source);if(p)sets[p[1]].set('parkingposition',r);}}
   const keys=[...new Set([...sets.on.keys(),...sets.off.keys()])];if(!keys.length){put('explorerDiff','尚無 ON／OFF 原始回應。');return;}
   const summaries=[],changes=[];let total=0;for(const job of keys){const a=sets.on.get(job),b=sets.off.get(job);if(!a||!b){summaries.push({job,result:'缺少 ON 或 OFF'});continue;}if(job==='parkingposition'){summaries.push({job,onAt:a.at,offAt:b.at,onHttp:a.httpStatus,offHttp:b.httpStatus,result:a.httpStatus===b.httpStatus?'HTTP 相同':'HTTP 不同（僅活動線索）'});continue;}const av=parse(a),bv=parse(b);if(!av.ok||!bv.ok){summaries.push({job,result:'非 JSON，請比對原文',onHttp:a.httpStatus,offHttp:b.httpStatus});continue;}const am=new Map(flatten(av.value)),bm=new Map(flatten(bv.value));let values=0,metadata=0,unchangedCaptured=0,changedCaptured=0;
   for(const path of new Set([...am.keys(),...bm.keys()])){const hasA=am.has(path),hasB=bm.has(path),same=hasA&&hasB&&JSON.stringify(am.get(path))===JSON.stringify(bm.get(path));const isCaptured=/\/carCapturedTimestamp$/i.test(path),isTime=/(timestamp|timeStamp|timeInCar)$/i.test(path);if(isCaptured&&hasA&&hasB){same?unchangedCaptured++:changedCaptured++;}if(same)continue;total++;isTime?metadata++:values++;if(changes.length<500)changes.push({job,path,kind:isTime?'timestamp':'value',on:hasA?am.get(path):'[缺少]',off:hasB?bm.get(path):'[缺少]'});}
   summaries.push({job,onAt:a.at,offAt:b.at,onHttp:a.httpStatus,offHttp:b.httpStatus,valueChanges:values,timestampChanges:metadata,unchangedCarTimestamps:unchangedCaptured,changedCarTimestamps:changedCaptured});}
   put('explorerDiff',JSON.stringify({note:'手動標籤；差異不等於電門狀態。車端時間未變可能為快取；錯誤及空回應不代表 OFF。',summaries,totalDifferences:total,shown:changes.length,changes},null,2));
 }
 $('explorerCapabilities').onclick=()=>run(['userCapabilities']);$('explorerLoad').onclick=load;$('explorerRun').onclick=()=>run();$('explorerStop').onclick=()=>controller?.abort();$('explorerCompare').onclick=compare;$('explorerResponse').onchange=renderResponse;$('explorerSearch').oninput=renderResponse;$('explorerCapSearch').oninput=renderCaps;
 $('explorerWake').onclick=()=>{if(!busy&&ready()&&!status.busy&&typeof vehicleAction==='function'){if($('quick-refresh')?.disabled){put('explorerStatus','目前原有喚醒功能不可用，請確認控制權限及操作狀態。');return;}vehicleAction('refresh');put('explorerStatus','請在原有操作介面確認喚醒結果，再查詢 Job 比對車端時間。');}};
 $('explorerRead').onclick=()=>{if(!busy&&ready()&&!status.busy&&typeof vehicleAction==='function')vehicleAction('read');};
 // A new raw session, clear, account switch, or leaving the diagnostic page clears private viewer data.
 for(const id of ['diagRawStart','diagRawClear'])$(id)?.addEventListener('click',()=>{if(!busy)reset();});
 function sync(){const v=!panel.hidden,a=!!ready();if((visible&&!v)||(authorized&&!a))reset();visible=v;authorized=a;if(!busy)buttons();}
 new MutationObserver(sync).observe(panel,{attributes:true,attributeFilter:['hidden']});new MutationObserver(sync).observe($('auth'),{childList:true,subtree:true,characterData:true});sync();
})();
