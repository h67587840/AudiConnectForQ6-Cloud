/* Read-only rendering. No fetch, timers, or vehicle commands. */
(()=>{'use strict';
 const byId=id=>document.getElementById(id), put=(id,value)=>{const e=byId(id);if(e)e.textContent=value;};
 // Display-only formatter: retain full freshness/quality metadata in the tooltip.
 window.cockpitCompactMeta=(target,raw)=>{const e=typeof target==='string'?byId(target):target;if(!e)return;const text=String(raw??'');const match=text.match(/\d{4}\/\d{1,2}\/\d{1,2}\s+\d{1,2}:\d{2}:\d{2}/);e.textContent=match?match[0]:text;if(match&&match[0]!==text)e.title=text;else e.removeAttribute('title');};
 // Numerical gauges: a labeled absolute scale, never a guessed service percentage.
 window.renderSportGauge=(id,number,min,max,unit,stale=false)=>{
  const dial=byId(id),arc=byId(id+'Arc'),scale=byId(id+'Scale');if(!dial||!arc||!scale)return;
  const valid=typeof number==='number'&&Number.isFinite(number)&&Number.isFinite(max)&&max>min;
  dial.dataset.state=valid?(stale?'stale':'value'):'unknown';
  const percent=valid?Math.max(0,Math.min(100,(number-min)/(max-min)*100)):0;
  if(arc instanceof SVGElement){arc.setAttribute('stroke-dasharray',`${percent} 100`);arc.style.visibility=valid&&percent>0?'visible':'hidden';}
  else{arc.style.width=percent+'%';dial.dataset.overdue=String(valid&&number<0);}
  scale.textContent=valid?`${min.toLocaleString('zh-TW')} – ${max.toLocaleString('zh-TW')} ${unit}`:'—';
 };
 // Single physical track: each colored endpoint represents an independent absolute value.
 // The second segment begins at the lower endpoint, not at zero; do not add the values.
 window.renderSharedSportGauge=(currentId,targetId,current,target,min,max,currentStale=false,targetStale=false)=>{
  const valid=n=>typeof n==='number'&&Number.isFinite(n)&&Number.isFinite(max)&&max>min;
  const value=n=>valid(n)?Math.max(0,Math.min(100,(n-min)/(max-min)*100)):null;
  const a=value(current),b=value(target);
  for(const [id,p,other,stale,isCurrent] of [[currentId,a,b,currentStale,true],[targetId,b,a,targetStale,false]]){
   const dial=byId(id),arc=byId(id+'Arc'),marker=byId(id+'Marker');if(!arc||!marker)continue;
   const state=p===null?'unknown':stale?'stale':'value';if(dial)dial.dataset.state=state;
   arc.dataset.state=marker.dataset.state=state;
   const start=p!==null&&other!==null&&p>other?other:0;
   const length=p===null||(!isCurrent&&p===other)?0:p-start;
   arc.setAttribute('stroke-dasharray',`0 ${start} ${length} 100`);
   arc.setAttribute('visibility',length>0?'visible':'hidden');
   arc.style.removeProperty('visibility');
   marker.setAttribute('visibility',p===null?'hidden':'visible');
   if(p!==null){const pt=arc.getPointAtLength(arc.getTotalLength()*p/100);marker.setAttribute('transform',`translate(${pt.x} ${pt.y})`);}
  }
 };
 const fresh=t=>{const n=Date.parse(t);return Number.isFinite(n)&&n<=Date.now()&&Date.now()-n<=1800000;};
 const mark=t=>{const n=Date.parse(t);return !Number.isFinite(n)?'時間未知':n>Date.now()?'時間異常':fresh(t)?'車端回報':'較舊資料';};
 const stamp=t=>t?`${mark(t)} · ${Number.isFinite(Date.parse(t))?new Date(t).toLocaleString('zh-TW',{timeZone:'Asia/Taipei',hour12:false}):'—'}`:'尚無車端時間';
 const tone=(id,state)=>{const e=byId(id);if(e)e.dataset.state=state;};
 window.renderVirtualCockpit=({status,observation:o,snapshot,authorized,lock,latestField,fieldMeta,climateState,climateDetail})=>{
  const fields=authorized?snapshot?.fields??[]:[],f=id=>latestField(fields,id),valid=x=>x?.quality==='ok'&&x.display!=null;
  const mode=status.mode==='simulation'?'離線模擬':status.controlsEnabled?'實車 · 控制已啟用':'實車 · 控制未啟用';put('vcMode',mode);tone('vcMode',status.mode==='simulation'?'simulation':'live');
  const b=o?.battery,bValid=typeof b==='number'&&Number.isFinite(b)&&b>=0&&b<=100;
  put('vcBattery',bValid?`${Number(b.toFixed(1))}%`:'—');window.cockpitCompactMeta('vcBatteryMeta',bValid?stamp(o.batteryAt):'尚無有效電量');
  byId('vcBatteryArc')?.setAttribute('stroke-dasharray',`${bValid?b:0} 100`);tone('vcBatteryCard',!bValid?'unknown':!fresh(o.batteryAt)?'stale':b<=20?'low':b<=40?'warn':'ok');
  function field(id,value,meta,card){const x=f(id);put(value,valid(x)?x.display:'—');window.cockpitCompactMeta(meta,x?fieldMeta(x):'尚無車端回報');tone(card,valid(x)?fresh(x.capturedAt)?'value':'stale':'unknown');}
  field('range','vcRange','vcRangeMeta','vcRangeCard');
  // User-selected 625 km model reference, not battery health or actual maximum range.
  const range=f('range'),rangeNumber=range?.number,rangeValid=valid(range)&&typeof rangeNumber==='number'&&Number.isFinite(rangeNumber)&&rangeNumber>=0,rangeFresh=rangeValid&&fresh(range.capturedAt);
  const rangeArc=byId('vcRangeArc'),rangeCard=byId('vcRangeCard'),rangeRatio=rangeValid?rangeNumber/625:0;
  if(rangeArc){rangeArc.setAttribute('stroke-dasharray',`${Math.min(100,rangeRatio*100)} 100`);rangeArc.setAttribute('visibility',rangeValid&&rangeNumber>0?'visible':'hidden');}
  if(rangeCard){rangeCard.dataset.rangeTone=!rangeValid?'unknown':!rangeFresh?'stale':rangeRatio<.15?'low':rangeRatio<.30?'warn':'ok';rangeCard.title='開啟電池能源中心 · 原廠參考行駛距離 625 km（指定比較基準，非保證里程）'+(rangeValid&&rangeNumber>625?' · 車端回報超過參考值，圓弧以滿格顯示':'');}
  // Only a recent, explicitly reported charging state enables the charging dashboard.
  const charge=f('charging'),charging=valid(charge)&&fresh(charge.capturedAt)&&charge.display==='充電中';
  const batteryCard=byId('vcBatteryCard'),info=byId('vcChargingInfo'),type=byId('vcChargeType');batteryCard.dataset.charging=String(charging);info.hidden=!charging;type.hidden=true;type.removeAttribute('data-type');
  // Charging illustration only: actual SOC stays fixed to telemetry, and the cyan segment ends at the reported global target.
  put('vcBatteryTitle',charging?'高壓電池充電':'高壓電池');batteryCard.setAttribute('aria-label',(charging?'高壓電池充電':'高壓電池')+'：開啟電池能源中心');
  const legend=byId('vcBatteryLegend'),target=f('target_soc'),targetValue=target?.number,targetAt=Date.parse(target?.capturedAt);
  const targetValid=valid(target)&&typeof targetValue==='number'&&Number.isFinite(targetValue)&&targetValue>=0&&targetValue<=100&&Number.isFinite(targetAt)&&targetAt<=Date.now();
  const targetFresh=targetValid&&fresh(target.capturedAt),socFresh=bValid&&fresh(o.batteryAt);
  const segment=charging&&socFresh&&targetFresh&&targetValue>b;
  legend.hidden=!charging;put('vcBatteryCurrentLegend',bValid?`${Number(b.toFixed(1))}%${socFresh?'':'（舊）'}`:'—');
  put('vcBatteryTargetLegend',targetValid?`${targetFresh?'目標':'上次目標'} ${Number(targetValue.toFixed(1))}%`:'目標未回報');
  legend.dataset.target=targetFresh?'fresh':targetValid?'stale':'unknown';
  batteryCard.dataset.targetSegment=String(segment);
  const currentArc=byId('vcBatteryArc'),targetArc=byId('vcBatteryTargetArc'),flow=byId('vcBatteryFlow');
  // Sample endpoints from the original gauge path so both colors share exactly the same radius.
  if(segment){const len=currentArc.getTotalLength(),a=currentArc.getPointAtLength(len*b/100),z=currentArc.getPointAtLength(len*targetValue/100);const d=`M${a.x} ${a.y} A100 100 0 ${len*(targetValue-b)/100>Math.PI*100?1:0} 1 ${z.x} ${z.y}`;for(const el of [targetArc,flow])if(el.getAttribute('d')!==d)el.setAttribute('d',d);}
  for(const el of [targetArc,flow])el.setAttribute('visibility',segment?'visible':'hidden');
  byId('vcBatteryIdleIcon').setAttribute('visibility',charging?'hidden':'visible');byId('vcBatteryChargingIcon').setAttribute('visibility',charging?'visible':'hidden');
  put('vcChargingPower','—');put('vcChargingHours','—');put('vcChargingETA','—');
  if(charging){
   const power=f('charge_power'),remaining=f('charge_remaining'),kind=f('charge_type');
   const numeric=x=>valid(x)&&fresh(x.capturedAt)&&typeof x.number==='number'&&Number.isFinite(x.number)&&x.number>=0;
   if(numeric(power))put('vcChargingPower',`${Number(power.number.toFixed(2))} kW`);
   if(numeric(remaining)){
    const end=Date.parse(remaining.capturedAt)+remaining.number*60000;
    if(Number.isFinite(end)&&Math.abs(end)<=8640000000000000&&end>Date.now()){
     const mins=Math.ceil((end-Date.now())/60000);put('vcChargingHours',`${Math.floor(mins/60)} 小時 ${mins%60} 分鐘`);
     const day=new Intl.DateTimeFormat('zh-TW',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'});const clock=new Intl.DateTimeFormat('zh-TW',{timeZone:'Asia/Taipei',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});put('vcChargingETA',(day.format(end)===day.format(Date.now())?'':day.format(end)+' ')+clock.format(end));
    }else if(Number.isFinite(end)&&end<=Date.now()){put('vcChargingHours','待更新');put('vcChargingETA','待車端確認');}
   }
   const kindCode=valid(kind)&&fresh(kind.capturedAt)?({'交流 AC':'AC','直流 DC':'DC','AC':'AC','DC':'DC'}[kind.display]):null;
   if(kindCode){type.textContent=kindCode;type.dataset.type=kindCode;type.hidden=false;}
  }
  field('charge_power','vcCharge','vcChargeMeta','vcChargeCard');
  put('vcLock',lock?.label??'未回報');window.cockpitCompactMeta('vcLockMeta',lock?.stamp?`${lock.stampText} · ${new Date(lock.stamp).toLocaleString('zh-TW',{timeZone:'Asia/Taipei',hour12:false})}`:lock?.stampText??'尚無車端時間');tone('vcLockCard',lock?.tone??'unknown');
  const climate=climateState==='on'?'運作中':climateState==='off'?'已關閉':'未知';put('v706CockpitState',climate);const t=Date.parse(o?.capturedAt),recent=Number.isFinite(t)&&t<=Date.now()&&Date.now()-t<=180000;window.cockpitCompactMeta('v706CockpitStateMeta',climateState==='unknown'?'尚無有效車端回報':(recent?'':!Number.isFinite(t)?'時間未知 · ':t>Date.now()?'時間異常 · ':'較舊資料 · ')+climateDetail);tone('v710ClimateStatus',climateState==='unknown'?'unknown':!recent?'stale':climateState==='on'?'warn':'ok');
 };
 document.addEventListener('click',e=>{const btn=e.target.closest?.('[data-vc-tab]');if(!btn)return;const tab=byId('tab-'+btn.dataset.vcTab);if(!tab)return;if(tab.getAttribute('aria-selected')!=='true')tab.click();const target=btn.dataset.vcSection&&byId(btn.dataset.vcSection);if(target){target.focus({preventScroll:true});target.scrollIntoView({block:'start'});}});
})();
