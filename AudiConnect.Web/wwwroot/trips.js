'use strict';
(() => {
 const el=id=>document.getElementById(id), panel=el('trips'); if(!panel)return;
 const tz='Asia/Taipei', pageSize=20;
 const day=v=>{const parts=new Intl.DateTimeFormat('en-CA',{timeZone:tz,year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date(v));const get=k=>parts.find(p=>p.type===k)?.value;return `${get('year')}-${get('month')}-${get('day')}`;};
 const date=v=>new Date(v).toLocaleString('zh-TW',{timeZone:tz,hour12:false});
 const num=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0;
 const fmt=(v,unit='')=>num(v)?v.toLocaleString('zh-TW',{maximumFractionDigits:2})+(unit?' '+unit:''):'—';
 // Deduplicate definite overlaps among short-term odometer intervals. Unknown ranges are counted as collected memories, not proven unique journeys.
 function analyze(records){
  const excluded=new Map(), short=records.filter(r=>r.kind==='trip_short');
  const withOdo=short.filter(r=>!r.conflict&&num(r.startOdometerKm)&&num(r.endOdometerKm)&&r.endOdometerKm>r.startOdometerKm).sort((a,b)=>a.endOdometerKm-b.endOdometerKm||Date.parse(a.endAt)-Date.parse(b.endAt));
  let lastEnd=-Infinity;for(const r of withOdo){if(r.startOdometerKm<lastEnd)excluded.set(r,'里程區間重疊');else lastEnd=r.endOdometerKm;}
  for(const r of records)if(r.conflict)excluded.set(r,'同時間回報不一致');
  const usable=short.filter(r=>!excluded.has(r));
  function totals(rows){const d=rows.filter(r=>num(r.distanceKm)), e=rows.filter(r=>num(r.energyKwh)), paired=rows.filter(r=>num(r.distanceKm)&&num(r.energyKwh));const sum=(rs,k)=>rs.reduce((a,r)=>a+r[k],0);const energy=sum(paired,'energyKwh'), durations=rows.filter(r=>num(r.durationMinutes)), speedPairs=rows.filter(r=>num(r.distanceKm)&&num(r.durationMinutes)&&r.durationMinutes>0), minutes=sum(speedPairs,'durationMinutes');return {duration:durations.length?sum(durations,'durationMinutes'):null,speed:minutes>0?sum(speedPairs,'distanceKm')*60/minutes:null,km:d.length?sum(d,'distanceKm'):null,kwh:e.length?sum(e,'energyKwh'):null,eff:energy>0?sum(paired,'distanceKm')/energy:null,count:rows.length,distCount:d.length,energyCount:e.length,pairedCount:paired.length};}
  const buckets=new Map();for(const r of usable){const key=day(r.endAt);if(!buckets.has(key))buckets.set(key,[]);buckets.get(key).push(r);}
  return {excluded,short,usable,totals:totals(usable),daily:[...buckets].sort(([a],[b])=>a.localeCompare(b)).map(([date,rows])=>({date,...totals(rows)})),missingOdo:usable.filter(r=>!num(r.startOdometerKm)||!num(r.endOdometerKm)).length};
 }
 // Long-term snapshots are cumulative. Never sum them directly or bridge a reset/conflict.
 function analyzeLong(records,baseline=null,truncated=false){
  const rows=records.filter(r=>r.kind==='trip_long'&&Number.isFinite(Date.parse(r.endAt))).sort((a,b)=>Date.parse(a.endAt)-Date.parse(b.endAt));
  const excluded=new Map(), increments=[], latest=rows.at(-1)||null;
  const daily=new Map(), valid=r=>r&&!r.conflict;
  const metrics=['distanceKm','energyKwh','durationMinutes'];
  let prev=baseline?.kind==='trip_long'&&Number.isFinite(Date.parse(baseline.endAt))&&!truncated?baseline:null;
  let resets=0,gaps=0,crossBoundary=0;const near=(a,b)=>Math.abs(a-b)<=.01;
  for(const r of rows){
   if(r.conflict){excluded.set(r,'同時間回報不一致');gaps++;prev=r;continue;}
   const before=prev;prev=r;
   if(!before||!valid(before)){excluded.set(r,'缺少可用前筆，僅顯示累計');gaps++;continue;}
   if(Date.parse(r.endAt)<=Date.parse(before.endAt)){excluded.set(r,'回報時間異常');gaps++;continue;}
   const reset=metrics.some(k=>num(r[k])&&num(before[k])&&r[k]<before[k]-.01)||(num(r.startOdometerKm)&&num(before.startOdometerKm)&&!near(r.startOdometerKm,before.startOdometerKm))||(num(r.endOdometerKm)&&num(before.endOdometerKm)&&r.endOdometerKm<before.endOdometerKm-.01);
   if(reset){excluded.set(r,'疑似車端記憶重設，差額不計');resets++;continue;}
   // Require a stable reported start odometer for confirmed continuity.
   if(!num(r.startOdometerKm)||!num(before.startOdometerKm)){excluded.set(r,'起始里程缺漏，連續性未確認');gaps++;continue;}
   const diff=k=>num(r[k])&&num(before[k])?Math.max(0,r[k]-before[k]):null;
   const km=diff('distanceKm'),kwh=diff('energyKwh'),duration=diff('durationMinutes');
   if(km===null&&kwh===null&&duration===null){excluded.set(r,'無可比較累計欄位');gaps++;continue;}
   // An odometer delta that strongly disagrees with memory distance is not a confirmed increment.
   if(num(km)&&num(r.endOdometerKm)&&num(before.endOdometerKm)&&Math.abs(km-(r.endOdometerKm-before.endOdometerKm))>2){excluded.set(r,'累計里程與總里程差異過大，差額不計');gaps++;continue;}
   if(before===baseline){crossBoundary++;excluded.set(r,'跨選擇起日區間，差額不計入區間總計');continue;}
   increments.push({date:day(r.endAt),km,kwh,duration,from:before.endAt,to:r.endAt});
   excluded.set(r,'累計差額已分析');
  }
  // Latest snapshot remains latest even if conflict; do not show an earlier row as current.
  const last=valid(latest)?latest:null,eff=r=>num(r?.distanceKm)&&num(r?.energyKwh)&&r.energyKwh>0?r.distanceKm/r.energyKwh:num(r?.efficiencyKmPerKwh)?r.efficiencyKmPerKwh:null;
  for(const r of rows)if(valid(r))daily.set(day(r.endAt),{date:day(r.endAt),km:r.distanceKm,kwh:r.energyKwh,eff:eff(r)});
  function total(rs,k){const v=rs.filter(r=>num(r[k]));return v.length?v.reduce((a,r)=>a+r[k],0):null;}
  const paired=increments.filter(r=>num(r.km)&&num(r.kwh)),pk=total(paired,'km'),pe=total(paired,'kwh');
  const byDay=new Map();for(const r of increments){if(!byDay.has(r.date))byDay.set(r.date,[]);byDay.get(r.date).push(r);}
  const delta={km:total(increments,'km'),kwh:total(increments,'kwh'),duration:total(increments,'duration'),eff:num(pe)&&pe>0?pk/pe:null,count:increments.length};
  return {rows,excluded,latest,totals:{km:last?.distanceKm??null,kwh:last?.energyKwh??null,eff:eff(last),count:rows.length,duration:last?.durationMinutes??null,speed:last?.averageSpeedKmh??null},delta,daily:[...daily.values()],deltaDaily:[...byDay].map(([date,rs])=>({date,km:total(rs,'km')})),resets,gaps,crossBoundary,baseline};
 }
 let data=[], baseline=null, analysis=analyze([]), page=0, sort='endAt', desc=true, generation=0, loaded=false, dirty=true, truncated=false, timer=null;
 const columns=['endAt','distanceKm','energyKwh','efficiencyKmPerKwh','averageSpeedKmh','durationMinutes','startOdometerKm','endOdometerKm'];
 const labels=['結束時間','里程 (km)','耗電 (kWh)','效率 (km/kWh)','速度 (km/h)','時間 (分)','起始里程 (km)','結束里程 (km)','備註'];
 function setPreset(){const today=day(Date.now()),preset=el('tripPreset').value;if(preset==='custom')return;el('tripTo').value=today;el('tripFrom').value=preset==='month'?today.slice(0,7)+'-01':preset==='year'?today.slice(0,4)+'-01-01':day(Date.now()-6*86400000);}
 function getRange(){const from=el('tripFrom').value,to=el('tripTo').value;const a=Date.parse(from+'T00:00:00Z'),b=Date.parse(to+'T00:00:00Z');if(!Number.isFinite(a)||!Number.isFinite(b)||b<a||b-a>365*86400000)throw new Error('請選擇有效日期，單次最多 366 天。');return {from,to};}
 function ordered(){return data.filter(r=>r.kind===el('tripKind').value).sort((a,b)=>{const x=a[sort],y=b[sort];if(x==null)return y==null?0:1;if(y==null)return -1;return (sort==='endAt'?Date.parse(x)-Date.parse(y):x-y)*(desc?-1:1);});}
 function remark(r){return analysis.excluded.get(r)||(r.kind==='trip_long'?'長期累計快照，不直接加總':!num(r.startOdometerKm)||!num(r.endOdometerKm)?'里程區間未完整回報':'已保存');}
 function renderRows(){const rows=ordered(),max=Math.max(0,Math.ceil(rows.length/pageSize)-1);page=Math.max(0,Math.min(page,max));const body=el('tripRows');body.replaceChildren();for(const r of rows.slice(page*pageSize,(page+1)*pageSize)){const tr=document.createElement('tr');for(const v of [...columns.map(k=>k==='endAt'?date(r[k]):fmt(r[k])),remark(r)]){const td=document.createElement('td');td.textContent=v;tr.append(td);}body.append(tr);}if(!rows.length){const tr=document.createElement('tr'),td=document.createElement('td');td.colSpan=9;td.textContent='此區間尚無已保存紀錄。';tr.append(td);body.append(tr);}el('tripPage').textContent=`${rows.length} 筆 · 第 ${page+1} / ${max+1} 頁`;el('tripPrev').disabled=page===0;el('tripNext').disabled=page>=max;el('tripExport').disabled=!rows.length;}
 const ns='http://www.w3.org/2000/svg';
 function svgNode(name,attrs={},value){const node=document.createElementNS(ns,name);Object.entries(attrs).forEach(([k,v])=>node.setAttribute(k,String(v)));if(value!==undefined)node.textContent=value;return node;}
 function chart(id,key,unit,source=analysis.daily,bars=key==='km',label='行駛統計'){const host=el(id);host.replaceChildren();const rows=source.filter(d=>num(d[key]));if(!rows.length){const p=document.createElement('p');p.className='note';p.textContent='尚無足夠資料。';host.append(p);return;}
  const svg=svgNode('svg',{viewBox:'0 0 420 200',role:'img','aria-label':label+'圖表，僅顯示有資料的日期'});const max=Math.max(1,...rows.map(r=>r[key])),l=43,r=408,t=15,b=164;const dayNum=s=>Date.parse(s+'T00:00:00Z')/86400000;const first=dayNum(rows[0].date),last=dayNum(rows.at(-1).date),span=Math.max(1,last-first+1);const x=d=>l+(dayNum(d)-first+.5)*(r-l)/span;const y=v=>b-v/max*(b-t);
  for(let i=0;i<=4;i++){const v=max*i/4,yy=y(v);svg.append(svgNode('line',{x1:l,y1:yy,x2:r,y2:yy,class:'chart-grid'}),svgNode('text',{x:l-6,y:yy+4,'text-anchor':'end'},fmt(v)));}
  let prev=null;for(const d of rows){const xx=x(d.date),yy=y(d[key]);if(bars){const width=Math.max(1,Math.min(28,(r-l)/span*.65));const bar=svgNode('rect',{x:xx-width/2,y:yy,width,height:Math.max(.5,b-yy),class:'chart-value',rx:1});bar.append(svgNode('title',{},d.date+'：'+fmt(d[key],unit)));svg.append(bar);}else{if(prev&&dayNum(d.date)-dayNum(prev.date)===1)svg.append(svgNode('line',{x1:x(prev.date),y1:y(prev[key]),x2:xx,y2:yy,class:'chart-series'}));const dot=svgNode('circle',{cx:xx,cy:yy,r:Math.min(3,Math.max(1,(r-l)/span/3)),class:'chart-value'});dot.append(svgNode('title',{},d.date+'：'+fmt(d[key],unit)));svg.append(dot);prev=d;}}
  const ticks=Math.min(4,span-1);for(let i=0;i<=ticks;i++){const n=first+Math.round(i*(span-1)/Math.max(1,ticks));const d=new Date(n*86400000).toISOString().slice(0,10);svg.append(svgNode('text',{x:x(d),y:185,'text-anchor':'middle'},d.slice(5)));}host.append(svg);
 }
 function cost(){const input=el('tripRate'),rate=input.value.trim()===''?null:Number(input.value);const valid=num(rate)&&rate<=1000;const t=analysis.totals;el('tripCost').textContent=valid&&num(t.kwh)?fmt(rate*t.kwh,'元'):'—';el('tripCostKm').textContent=valid&&num(t.eff)&&t.eff>0?fmt(rate/t.eff,'元/km'):'—';el('tripDeltaCost').textContent=valid&&num(analysis.delta?.kwh)?fmt(rate*analysis.delta.kwh,'元'):'—';}
 el('tripRate').oninput=cost;
 function render(){
  const long=el('tripKind').value==='trip_long';analysis=long?analyzeLong(data,baseline,truncated):analyze(data);const t=analysis.totals;cost();
  el('tripCostLabel').textContent=long?'車端累計估算電費':'估算耗電費用';el('tripKmLabel').textContent=long?'車端累計里程':'累計已知里程';el('tripKwhLabel').textContent=long?'車端累計耗電':'累計已知耗電';el('tripEfficiencyLabel').textContent=long?'車端累計電耗效率':'加權電耗效率';el('tripCountLabel').textContent=long?'已保存長期快照':'已收集短期記憶';
  el('tripKm').textContent=fmt(t.km,'km');el('tripKwh').textContent=fmt(t.kwh,'kWh');el('tripEfficiency').textContent=fmt(t.eff,'km/kWh');el('tripCount').textContent=String(t.count);el('tripDuration').textContent=fmt(num(t.duration)?t.duration/60:null,'小時');el('tripSpeed').textContent=fmt(t.speed,'km/h');
  el('tripLongDelta').hidden=!long;el('tripLongCharts').hidden=!long;
  el('tripSummaryScope').textContent=long?(analysis.latest?'所選日期內最新長期記憶：'+date(analysis.latest.endAt)+(analysis.latest.conflict?'（回報衝突，不顯示累計數值）':'；以下為車端累計，不等於篩選期間合計。'):'此日期區間沒有長期記憶。'):'所選日期內已收集的單次行駛記憶';
  el('tripDistanceTitle').textContent=long?'長期累計里程趨勢':'每日行駛里程';el('tripEfficiencyTitle').textContent=long?'長期累計電耗效率趨勢':'每日電耗效率';
  const limit=truncated?' 資料超過 10,000 筆，結果不完整，請縮短日期區間。':'';
  if(long){const d=analysis.delta;el('tripDeltaKm').textContent=fmt(d.km,'km');el('tripDeltaEnergy').textContent=fmt(d.kwh,'kWh');el('tripDeltaEff').textContent=fmt(d.eff,'km/kWh');el('tripDeltaCoverage').textContent=`已比較 ${d.count} 段同一累計記憶的回報；疑似重設 ${analysis.resets} 次、缺漏／衝突 ${analysis.gaps} 段、跨起日 ${analysis.crossBoundary} 段未計。只有區間內相鄰且可確認連續的回報才計差額，非精確全區間統計。`;
   el('tripCoverage').textContent=`長期累計共 ${t.count} 筆。最新值不直接加總，日期篩選不會重設車端累計。${limit}`;
   el('tripMethod').textContent='長期趨勢以每個回報日最後一筆有效累計顯示；區間增量只計同一累計記憶的相鄰可比較快照。跨日差額歸入回報結束日，並非逐日實際里程；重設、衝突或起始里程缺漏均不補值。';
   chart('tripDistanceChart','km','km',analysis.daily,false,'長期累計里程');chart('tripEfficiencyChart','eff','km/kWh',analysis.daily,false,'長期累計效率');chart('tripDeltaChart','km','km',analysis.deltaDaily,true,'各回報日增加里程');chart('tripEnergyChart','kwh','kWh',analysis.daily,false,'長期累計耗電');
  }else{el('tripCoverage').textContent=`短期記憶 ${analysis.short.length} 筆；納入統計 ${t.count} 筆（里程 ${t.distCount} 筆、耗電 ${t.energyCount} 筆、效率配對 ${t.pairedCount} 筆）。${analysis.short.length-t.count?' 排除重疊或衝突 '+(analysis.short.length-t.count)+' 筆。':''}${analysis.missingOdo?' '+analysis.missingOdo+' 筆缺少里程區間，可能重疊。':''}${limit} 統計只包含已收集的記憶。`;el('tripMethod').textContent='以台灣時間的行駛結束日分組，跨日行程歸入結束日。效率與平均速度分別採用有完整對應資料的里程／耗電及里程／時間計算。';chart('tripDistanceChart','km','km');chart('tripEfficiencyChart','eff','km/kWh');}
  renderRows();
 }
 async function load(){let range;try{range=getRange();}catch(e){el('tripCoverage').textContent=e.message;return;}const request=++generation;el('tripLoad').disabled=true;el('tripExport').disabled=true;el('tripCoverage').textContent='正在查詢本機 SQLite…';try{const res=await fetch('/api/trips?'+new URLSearchParams(range),{cache:'no-store'});if(!res.ok)throw new Error('HTTP '+res.status);const result=await res.json();if(request!==generation)return;if(!Array.isArray(result.records))throw new Error('invalid_response');data=result.records;baseline=result.baseline??null;truncated=!!result.truncated;el('tripMode').textContent=result.mode==='Simulation'?'離線模擬資料':'實車本機資料';loaded=true;dirty=false;page=0;render();}catch(e){if(request!==generation)return;data=[];baseline=null;truncated=false;render();loaded=false;dirty=true;el('tripCoverage').textContent='無法查詢本機行駛紀錄，請確認已更新 C# 後端。';}finally{if(request===generation)el('tripLoad').disabled=false;}}
 const csvValue=v=>'"'+String(v??'').replaceAll('"','""')+'"';
 function csv(rows){return '\ufeff'+[labels,...rows.map(r=>[r.endAt?date(r.endAt):'',...columns.slice(1).map(k=>num(r[k])?r[k]:''),remark(r)])].map(row=>row.map(csvValue).join(',')).join('\r\n');}
 el('tripExport').onclick=()=>{const rows=ordered();if(!rows.length)return;const url=URL.createObjectURL(new Blob([csv(rows)],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='AudiConnect-'+el('tripKind').value+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 el('tripPreset').onchange=()=>{setPreset();if(el('tripPreset').value!=='custom')void load();};for(const id of ['tripFrom','tripTo'])el(id).onchange=()=>{el('tripPreset').value='custom';generation++;data=[];baseline=null;loaded=false;dirty=true;truncated=false;render();el('tripLoad').disabled=false;el('tripCoverage').textContent='日期已變更，請查詢本機紀錄。';};el('tripLoad').onclick=load;el('tripKind').onchange=()=>{page=0;render();};el('tripPrev').onclick=()=>{page--;renderRows();};el('tripNext').onclick=()=>{page++;renderRows();};
 for(const button of panel.querySelectorAll('[data-trip-sort]'))button.onclick=()=>{const next=button.dataset.tripSort;if(sort===next)desc=!desc;else{sort=next;desc=true;}page=0;renderRows();};
 setPreset();let previous=el('queryAt').textContent;
 // Do not contact Audi on tab switching. Refresh local records after a new saved snapshot.
 function changed(){const current=el('queryAt').textContent;if(current===previous)return;previous=current;dirty=true;if(current.includes('尚未查詢')){generation++;data=[];baseline=null;loaded=false;truncated=false;render();el('tripLoad').disabled=false;}if(!panel.hidden){clearTimeout(timer);timer=setTimeout(()=>void load(),100);}}
 new MutationObserver(changed).observe(el('queryAt'),{childList:true,subtree:true,characterData:true});
 new MutationObserver(()=>{if(!panel.hidden&&(!loaded||dirty))void load();}).observe(panel,{attributes:true,attributeFilter:['hidden']});
 if(!panel.hidden)void load();
 // Pure analysis functions are extracted by the offline test harness; not exposed to the page.
})();
