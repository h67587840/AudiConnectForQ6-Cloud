/* Presentation only. Reuse V6.9 authorization, vehicle actions and parking validation. */
(()=>{'use strict';
const el=id=>document.getElementById(id);
const pairs=[['v70Read','quick-read','quick-label-read'],['v70Wake','quick-refresh','quick-label-refresh'],['v70Night','scNight','scNightLabel']];
for(const [id,source,label] of pairs){const dest=el(id),orig=el(source),lbl=el(label);if(!dest||!orig||!lbl)continue;
 const sync=()=>{dest.disabled=orig.disabled;if(['v70Climate','v706Climate'].includes(id))dest.setAttribute('aria-busy',orig.getAttribute('aria-busy')||'false');dest.querySelector('span').textContent=lbl.textContent;dest.title=orig.title||lbl.textContent;dest.setAttribute('aria-label',orig.getAttribute('aria-label')||lbl.textContent);for(const key of ['action','state','pending']){if(orig.dataset[key]!==undefined)dest.dataset[key]=orig.dataset[key];}const pressed=orig.getAttribute('aria-pressed');if(pressed!==null)dest.setAttribute('aria-pressed',pressed);};
 dest.addEventListener('click',()=>{if(!orig.disabled)orig.click();});new MutationObserver(sync).observe(orig,{attributes:true,childList:true,characterData:true,subtree:true});sync();
}
// V7.5.8: keep a descriptive accessible name even with icon-only controls.
const fullButton=el('scFull');
function syncFullscreenIcon(){const active=!!document.fullscreenElement,label=active?'離開全螢幕':'全螢幕';fullButton.title=label;fullButton.setAttribute('aria-label',label);fullButton.setAttribute('aria-pressed',String(active));fullButton.querySelector('span').textContent=label;fullButton.querySelector('svg path').setAttribute('d',active?'M3 8h5V3M21 8h-5V3M16 21v-5h5M8 21v-5H3':'M8 3H3v5M16 3h5v5M21 16v5h-5M8 21H3v-5');}
document.addEventListener('fullscreenchange',syncFullscreenIcon);syncFullscreenIcon();
const nav=[...document.querySelectorAll('[data-v70-tab]')];
const root=document.documentElement,menuToggle=el('v708MenuToggle'),sidebar=el('v708Sidebar'),backdrop=el('v708MenuBackdrop'),compact=window.matchMedia('(max-width:1099px)');
function setSidebar(open,restore=false){
 const active=root.dataset.theme==='rssport';open=Boolean(open&&active);
 root.dataset.menuOpen=String(open);menuToggle.setAttribute('aria-expanded',String(open));menuToggle.setAttribute('aria-label',open?'收合選單':'展開選單');menuToggle.title=open?'收合選單':'展開選單';sidebar.inert=!open;backdrop.hidden=!open||!compact.matches;
 if(restore&&active)menuToggle.focus({preventScroll:true});
}
menuToggle.addEventListener('click',()=>{const open=root.dataset.menuOpen!=='true';setSidebar(open);if(open&&compact.matches)(nav.find(b=>b.hasAttribute('aria-current'))||nav[0])?.focus({preventScroll:true});});
el('v708MenuClose').addEventListener('click',()=>setSidebar(false,true));backdrop.addEventListener('click',()=>setSidebar(false,true));
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&root.dataset.menuOpen==='true'&&!document.querySelector('dialog[open]'))setSidebar(false,true);});
compact.addEventListener('change',()=>setSidebar(false,sidebar.contains(document.activeElement)));
new MutationObserver(()=>setSidebar(false)).observe(root,{attributes:true,attributeFilter:['data-theme']});
setSidebar(false);root.dataset.menuReady='true';

function syncNav(){for(const b of nav){const selected=el('tab-'+b.dataset.v70Tab)?.getAttribute('aria-selected')==='true';if(selected)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');}}
for(const b of nav)b.addEventListener('click',()=>{el('tab-'+b.dataset.v70Tab)?.click();window.scrollTo({top:0});syncNav();setSidebar(false,true);});
for(const t of document.querySelectorAll('.dashboard-tabs [role=tab]'))new MutationObserver(syncNav).observe(t,{attributes:true,attributeFilter:['aria-selected']});syncNav();
el('v709Home').addEventListener('click',()=>{el('tab-vehicle').click();setSidebar(false);syncNav();window.scrollTo({top:0});el('v709Home').focus({preventScroll:true});});
const climateCard=el('v706CockpitClimate'),climateHeading=climateCard.querySelector('.v706-climate-link');
climateHeading.addEventListener('click',()=>window.scrollTo({top:0}));
climateCard.addEventListener('click',e=>{
 if(climateSettingsBlocked()||e.defaultPrevented||e.target.closest('button,input,select,textarea,a,label,[role="button"],[contenteditable],dialog'))return;
 if(window.getSelection?.()?.toString())return;
 climateHeading.click();
});
el('v70Settings').onclick=()=>{setSidebar(false,true);if(typeof openAccount==='function')openAccount();};
const temps=[['v70Temp','v70TempValue','v70Minus','v70Plus'],['v706Temp','v706TempValue','v706Minus','v706Plus']];
const temperatureButtons=['v712ApplyCockpit','v712ApplyCenter'];let temperatureSubmitting=false;let reportedTemp=null,reportedTempStale=false;let pref=24;try{const saved=localStorage.getItem('audi.v70.previewTemperature');if(saved!==null&&Number.isFinite(Number(saved))&&Number(saved)>=16&&Number(saved)<=30)pref=Math.round(Number(saved)*2)/2;}catch{}
function renderTemp(n=pref,save=false){pref=Math.max(16,Math.min(30,Math.round(n*2)/2));for(const [input,value,minus,plus] of temps){el(input).value=String(pref);el(value).textContent=pref.toFixed(1)+'°C';el(input).disabled=!temperatureAllowed();el(minus).disabled=!temperatureAllowed()||pref<=16;el(plus).disabled=!temperatureAllowed()||pref>=30;}window.renderSharedSportGauge?.('v716Reported','v716Target',reportedTemp,pref,16,30,reportedTempStale,false);window.renderSharedSportGauge?.('v732Reported','v732Target',reportedTemp,pref,16,30,reportedTempStale,false);if(save)try{localStorage.setItem('audi.v70.previewTemperature',String(pref));}catch{}renderTemperatureControl();}
for(const [input,value,minus,plus] of temps){el(input).addEventListener('input',()=>{if(temperatureAllowed())renderTemp(Number(el(input).value),true);else el(input).value=String(pref);});el(minus).onclick=()=>{if(temperatureAllowed())renderTemp(pref-.5,true);};el(plus).onclick=()=>{if(temperatureAllowed())renderTemp(pref+.5,true);};}renderTemp();
window.selectedClimateTarget=()=>pref;
function temperatureAllowed(){
 const authorized=status?.mode==='simulation'||(typeof accountReady==='function'&&accountReady());
 const drive=status?.observation??snapshot?.observation;
 return !!(status&&authorized&&!climateSettingsBlocked(drive,authorized)&&!temperatureSubmitting);
}
function renderTemperatureControl(){
 const authorized=status?.mode==='simulation'||(typeof accountReady==='function'&&accountReady());
 const m=authorized?status?.temperatureCommand:null;
 const pending=temperatureSubmitting||!!(m&&['reading','submitting','confirming'].includes(m.result));
 let label='套用溫度 '+pref.toFixed(1)+'°C',detail='尚未送出溫度設定',tone='idle';
 if(m){
  const target=Number(m.targetC).toFixed(1)+'°C';
  if(m.result==='reading'){detail='正在讀取原有空調設定…';tone='pending';}
  else if(m.result==='submitting'){detail='正在送出 '+target+'…';tone='pending';}
  else if(m.result==='confirming'){detail='等待車端確認 '+target+(m.polls?' · 第 '+m.polls+' 次查詢':'');tone='pending';}
  else if(m.result==='already_set'){detail='車端已設定 '+target+'，未重送';tone='success';}
  else if(m.result==='vehicle_confirmed'){detail='溫度設定成功：'+target;tone='success';}
  else if(m.result==='unconfirmed'){detail='溫度尚未確認，請先讀取車況或查看 myAudi';tone='unknown';}
  else{detail='溫度設定未完成'+(m.error?'：'+msg(m.error):'');tone='error';}
  if(m.httpStatus)detail+=' · HTTP '+m.httpStatus;
  if(m.audiCode)detail+=' · Audi '+m.audiCode;
 }
 if(!authorized)detail='請先完成車輛設定及 Audi 授權';
 else if(status?.camper?.active)detail='智慧露營運作中，暫停溫度寫入';
 else if(!status?.vehicleConfigured)detail='請先設定車輛';
 else if(!status?.controlsEnabled)detail='實車控制尚未啟用';
 else if(driveModel(status?.observation??snapshot?.observation,authorized).state==='on')detail='車輛運作中，請熄火後設定';
 else if(!pending&&(status?.busy||waiting||operation||manualClimatePending))detail='其他指令處理中';
 if(pending)label='設定溫度中…';
 for(const [index,id] of temperatureButtons.entries()){
  const b=el(id),r=el(index===0?'v712ResultCockpit':'v712ResultCenter');if(!b||!r)continue;
  b.disabled=pending||!temperatureAllowed()||climateDialogPending;b.textContent=label;b.setAttribute('aria-busy',String(pending));r.textContent=detail;r.dataset.state=tone; b.hidden=true;r.hidden=true; if(b.disabled)b.title=detail;else b.removeAttribute('title');
 }
}
async function applyTemperature(){
 if(!temperatureAllowed()||climateDialogPending)return;
 const requested=pref,prior=status?.temperatureCommand?.result;
 const warning=(status?.recoveryRequired?'前次空調啟停結果尚未確認。本次只設定溫度，不會解除空調復原保護或重送啟停指令。請先確認實車狀態。\n':'')+(prior==='unconfirmed'?'前次溫度設定尚未確認；請先確認 myAudi 或讀取車況，再決定是否送出。\n':'');
 const confirmed=await confirmClimate('確認設定空調溫度',warning+'將設定車端溫度為 '+requested.toFixed(1)+'°C，保留原有座位及車窗設定，不會開啟或關閉空調。請確認車輛已熄火。','temperature');
 if(!confirmed||!temperatureAllowed()){renderTemperatureControl();return;}
 temperatureSubmitting=true;renderTemperatureControl();
 try{await command('/api/vehicle/temperature',{targetTemperatureC:requested});}finally{temperatureSubmitting=false;renderTemperatureControl();}
}
// V7.2.7: standalone temperature buttons stay hidden; target is sent only with START.
function metaText(f){return f?fieldMeta(f):'尚無車端回報';}
function boolState(f){if(f?.quality!=='ok')return 'unknown';const v=String(f.display??'');if(['啟用','已啟用','開啟','已開啟','開','是','true'].includes(v))return 'enabled';if(['關閉','已關閉','停用','已停用','未啟用','關','否','false'].includes(v))return 'disabled';return 'unknown';}
function freshSetting(f){const t=Date.parse(f?.capturedAt);return Number.isFinite(t)&&t<=Date.now()&&Date.now()-t<=1800000;}
function renderField(valueId,metaId,field){const value=el(valueId),meta=el(metaId);if(value)value.textContent=field?.quality==='ok'?field.display:'—';if(meta){if(['v706CockpitReportedMeta','v716ClimateRemainingMeta','v716ClimateModeMeta'].includes(metaId))window.cockpitCompactMeta(meta,metaText(field));else meta.textContent=metaText(field);}}
function renderBooleanCard(cardId,valueId,metaId,field){const tone=boolState(field),fresh=freshSetting(field),state=tone==='unknown'?'unknown':fresh?tone:'stale';const value=el(valueId),meta=el(metaId),card=el(cardId);value.textContent=tone==='unknown'?'待確認':(tone==='enabled'?'啟用':'停用')+(fresh?'':'（較舊／待確認）');meta.textContent=metaText(field);card.dataset.state=state;return state;}
function renderSeat(zone,field){const state=renderBooleanCard('v70Seat'+zone,'v70Seat'+zone+'Value','v70Seat'+zone+'Meta',field);const line=document.querySelector('.v705-seat-lines [data-zone="'+zone+'"]');if(line)line.dataset.state=state;}
window.renderV70Extras=()=>{const position=accountReady()?parkingCoordinates(snapshot?.fields?.filter(f=>f.group==='position')??[]):null;const meta=position?'最後回報：'+(position.stamp?date(position.stamp)+' · '+age(position.stamp):'時間未知')+'（非即時）':status?.mode==='simulation'?'離線模擬不提供實車地圖':'尚無可確認的車端座標';for(const [id,make,label] of [['v70Parking',parkingMapUrl,'停車位置'],['v70Stations',parkingNearbyUrl,'充電站']]){const a=el(id);a.title=label+'：'+meta;if(position){a.href=make(position);a.removeAttribute('aria-disabled');a.removeAttribute('tabindex');}else{a.removeAttribute('href');a.setAttribute('aria-disabled','true');a.tabIndex=-1;}}
 const authorized=status?.mode==='simulation'||accountReady(),fields=authorized?snapshot?.fields??[]:[],find=id=>id==='climate_target'&&authorized?getTemperatureField():latestField(fields,id);renderTemperatureControl();renderField('v70TempReported','v70TempReportedMeta',find('climate_target'));renderField('v706CockpitReported','v706CockpitReportedMeta',find('climate_target'));renderField('v70ClimateRemaining','v70ClimateRemainingMeta',find('climate_remaining'));renderField('v70ClimateMode','v70ClimateModeMeta',find('climate_mode'));renderField('v716ClimateMode','v716ClimateModeMeta',find('climate_mode'));renderField('v716ClimateRemaining','v716ClimateRemainingMeta',find('climate_remaining'));
 const reported=find('climate_target'),rn=reported?.quality==='ok'&&typeof reported.number==='number'&&reported.number>=16&&reported.number<=30?reported.number:null;
 reportedTemp=rn;reportedTempStale=!freshSetting(reported);window.renderSharedSportGauge?.('v716Reported','v716Target',reportedTemp,pref,16,30,reportedTempStale,false);window.renderSharedSportGauge?.('v732Reported','v732Target',reportedTemp,pref,16,30,reportedTempStale,false);window.renderClimateCountdown?.();
 const observation=status?.observation??snapshot?.observation,state=reportedClimateState(observation,authorized);el('v70ClimateState').textContent=state==='on'?'運作中':state==='off'?'已關閉':'未知';el('v706CockpitState').textContent=el('v70ClimateState').textContent;el('v70ClimateStateMeta').textContent=state==='unknown'?'尚無有效車端回報':el('climateDetail').textContent;
 const stateIcon=el('v719ClimateStateIcon'),modeIcon=el('v719ClimateModeIcon');
 if(stateIcon){const t=Date.parse(observation?.capturedAt),fresh=Number.isFinite(t)&&t<=Date.now()&&Date.now()-t<=180000;stateIcon.dataset.icon='fan';stateIcon.dataset.tone=state==='unknown'?'unknown':!fresh?'stale':state==='on'?'on':'off';const description=state==='unknown'?'空調狀態未知':(fresh?'':'較舊資料 · ')+(state==='on'?'空調運作中':'空調已關閉');climateHeading.setAttribute('aria-label','開啟空調控制中心 · '+description);climateHeading.title='開啟空調控制中心 · '+description+(state==='unknown'?'':' · '+el('climateDetail').textContent);}
 const modeField=find('climate_mode'),modeValue=String(modeField?.display??'').trim().toLowerCase();
 const modeIcons=new Map([['comfort','fan'],['舒適模式','fan'],['舒適','fan'],['一般空調','fan'],['normal','fan'],['auto','auto'],['automatic','auto'],['自動','auto'],['自動模式','auto'],['cooling','snow'],['冷氣','snow'],['heating','heat'],['暖氣','heat'],['加熱','heat'],['eco','eco'],['economy','eco'],['節能模式','eco'],['節能','eco'],['ventilation','wind'],['通風','wind'],['defrost','defrost'],['除霧','defrost'],['前擋除霧','defrost']]);
 if(modeIcon){const kind=modeField?.quality==='ok'?modeIcons.get(modeValue)??'unknown':'unknown';modeIcon.dataset.icon=kind;modeIcon.dataset.tone=kind==='unknown'?'unknown':!freshSetting(modeField)?'stale':kind;}
 renderBooleanCard('v70FeatureWindow','v70WindowHeating','v70WindowHeatingMeta',find('windowHeatingEnabled'));renderBooleanCard('v70FeatureUnlock','v70UnlockClimate','v70UnlockClimateMeta',find('climatizationAtUnlock'));renderSeat('FL',find('zoneFrontLeftEnabled'));renderSeat('FR',find('zoneFrontRightEnabled'));renderSeat('RL',find('zoneRearLeftEnabled'));renderSeat('RR',find('zoneRearRightEnabled'));renderClimateSettings(find,authorized);
 // V7.3.7: cockpit title pill uses confirmed vehicle report only, not the local draft.
 const badge=el('v737ClimateModeBadge'),staleMark=el('v737ClimateModeStale'),known=modeField?.quality==='ok'&&modeIcons.has(modeValue),fresh=known&&freshSetting(modeField);
 const labels=new Map([['comfort','舒適模式'],['舒適模式','舒適模式'],['舒適','舒適模式'],['一般空調','一般空調'],['normal','一般空調'],['auto','自動'],['automatic','自動'],['自動','自動'],['自動模式','自動'],['cooling','冷氣'],['冷氣','冷氣'],['heating','暖氣'],['暖氣','暖氣'],['加熱','暖氣'],['eco','節能模式'],['economy','節能模式'],['節能模式','節能模式'],['節能','節能模式'],['ventilation','通風'],['通風','通風'],['defrost','除霧'],['除霧','除霧'],['前擋除霧','除霧']]);
 const label=known?labels.get(modeValue):'待確認';
 el('v716ClimateMode').textContent=label;staleMark.hidden=!known||fresh;
 badge.dataset.tone=!known?'unknown':!fresh?'stale':modeName(modeValue)==='comfort'?'comfort':modeName(modeValue)==='economy'?'eco':modeIcons.get(modeValue);
 badge.title='空調模式：'+label+(known&&!fresh?'（較舊／待確認）':'')+' · '+metaText(modeField);
 const modeDescription=' · 空調模式：'+label+(known&&!fresh?'（較舊／待確認）':'');
 climateHeading.setAttribute('aria-label',climateHeading.getAttribute('aria-label')+modeDescription);climateHeading.title+=modeDescription;const blocked=climateSettingsBlocked(observation,authorized);if(blocked)climateHeading.title=blocked;
};
// V7.3.2: edit a draft, send only modified fields via the existing coordinated settings write.
const zoneKeys=[['FL','frontLeft','zoneFrontLeftEnabled'],['FR','frontRight','zoneFrontRightEnabled'],['RL','rearLeft','zoneRearLeftEnabled'],['RR','rearRight','zoneRearRightEnabled']];
let reportedSettings={},draft={},lastSelection=null,settingsPending=null,settingsMessage='',settingsSubmitting=false;
const modeName=v=>['comfort','舒適','舒適模式'].includes(String(v).toLowerCase())?'comfort':['eco','economy','節能','節能模式'].includes(String(v).toLowerCase())?'economy':null;
const settingValue=k=>Object.hasOwn(draft,k)?draft[k]:reportedSettings[k];
const hasSetting=k=>reportedSettings[k]!==null&&reportedSettings[k]!==undefined;
const canEdit=()=>temperatureAllowed()&&!climateDialogPending&&!settingsSubmitting&&!settingsPending;
function patchSetting(k,v){if(!canEdit()||!hasSetting(k))return;if(v===reportedSettings[k])delete draft[k];else draft[k]=v;settingsMessage='';paintSettings();}
const climateRunning=()=>reportedClimateState(status?.observation??snapshot?.observation,status?.mode==='simulation'||accountReady())==='on';
function paintSettings(){
 const allowed=canEdit();
 for(const [input,,minus,plus] of temps){el(input).disabled=!allowed;el(minus).disabled=!allowed||pref<=16;el(plus).disabled=!allowed||pref>=30;}
 for(const [id,mode] of [['v732Comfort','comfort'],['v732Economy','economy']]){const b=el(id);b.disabled=!allowed||!hasSetting('mode');b.setAttribute('aria-pressed',String(settingValue('mode')===mode));}
 const unlock=el('v732Unlock');unlock.checked=settingValue('unlock')===true;unlock.indeterminate=!hasSetting('unlock');unlock.disabled=!allowed||!hasSetting('unlock');
 const allKnown=zoneKeys.every(([,k])=>hasSetting(k));const master=el('v732Master');master.checked=zoneKeys.some(([,k])=>settingValue(k)===true);master.indeterminate=!allKnown;master.disabled=!allowed||!allKnown;
 for(const [z,k] of zoneKeys){const b=el('v732Seat'+z);b.checked=settingValue(k)===true;b.indeterminate=!hasSetting(k);b.disabled=!allowed||!hasSetting(k);const card=el('v70Seat'+z);card.dataset.draft=Object.hasOwn(draft,k)?(b.checked?'enabled':'disabled'):'';card.querySelector('.v732-seat-switch span').textContent=Object.hasOwn(draft,k)?'待傳送':'設定';}
 const send=el('v732Send');send.hidden=!climatePanelVisibility().settings;send.disabled=send.hidden||!allowed||reportedTemp===null;send.title='設定空調（傳送設定）'+(send.disabled?' · '+(climateSettingsBlocked()||(reportedTemp===null?'尚無有效車端設定溫度':'設定處理中')):'');const cockpitSend=el('v776CockpitSettings');cockpitSend.hidden=send.hidden;cockpitSend.disabled=send.disabled;cockpitSend.title=send.title.replace('設定空調（傳送設定）','傳送設定');const count=Object.keys(draft).length;
 const result=el('v732SettingsResult'),m=status?.temperatureCommand;
 const phase=settingsPending&&m?({reading:'正在讀取原有空調設定…',submitting:'正在傳送設定…',confirming:'正在等待所有設定的車端確認…'}[m.result]):null;
 result.textContent=phase||(settingsPending?'正在處理空調設定…':climateRunning()?'遠端空調運作中，請先關閉空調再傳送設定。':settingsMessage||(count?`${count} 項設定待傳送（尚未寫入車輛）`:'設定與車端回報分開顯示；調整後按傳送設定或開啟空調。'));
}
function renderClimateSettings(find,authorized){
 if(!authorized){draft={};lastSelection=null;settingsMessage='';settingsPending=null;reportedSettings={};el('v732CockpitUnlock').textContent='解鎖時空調：待確認';paintSettings();return;}
 const flag=f=>boolState(f)==='enabled'?true:boolState(f)==='disabled'?false:null;
 const mode=find('climate_mode');reportedSettings={mode:mode?.quality==='ok'?modeName(mode.display):null,unlock:flag(find('climatizationAtUnlock'))};
 for(const [,k,id] of zoneKeys)reportedSettings[k]=flag(find(id));
 for(const k of Object.keys(draft))if(draft[k]===reportedSettings[k]&&!settingsPending)delete draft[k];
 const uf=find('climatizationAtUnlock');el('v732CockpitUnlock').textContent='解鎖時空調：'+(reportedSettings.unlock===null?'待確認':(reportedSettings.unlock?'已啟用':'已停用')+(freshSetting(uf)?'':'（較舊）'));const m=reportedSettings.mode;for(const id of ['v70ClimateMode','v716ClimateMode']){if(m)el(id).textContent=m==='comfort'?'舒適模式':'節能模式';}
 paintSettings();
}
for(const [id,mode] of [['v732Comfort','comfort'],['v732Economy','economy']])el(id).onclick=()=>patchSetting('mode',mode);
el('v732Unlock').onchange=e=>patchSetting('unlock',e.target.checked);
for(const [z,k] of zoneKeys)el('v732Seat'+z).onchange=e=>patchSetting(k,e.target.checked);
el('v732Master').onchange=e=>{const on=e.target.checked;if(!on)lastSelection=zoneKeys.map(([,k])=>settingValue(k)===true);const wanted=on&&lastSelection?.some(Boolean)?lastSelection:[true,true,true,true];zoneKeys.forEach(([,k],i)=>patchSetting(k,on&&wanted[i]));};
window.selectedClimateSettings=()=>Object.keys(draft).length?{...draft}:undefined;
window.climateSettingsSubmitted=(id,extra,path)=>{if(path==='/api/vehicle/temperature'||path==='/api/vehicle/start'&&extra.climateSettings){settingsPending={id,patch:{...extra.climateSettings},path};settingsMessage='';paintSettings();}};
window.climateSettingsCompleted=op=>{if(!settingsPending||op.id!==settingsPending.id)return;const sent=settingsPending;settingsPending=null;const noWrite=['already_on'].includes(op.result);if(op.state==='succeeded'&&!noWrite){for(const [k,v] of Object.entries(sent.patch))if(draft[k]===v)delete draft[k];settingsMessage='空調設定已獲車端確認；'+(sent.path==='/api/vehicle/temperature'?(climateProgress?.id===op.id&&climateProgress.finalStatusUnavailable?'本機畫面更新未完成，請手動讀取車況。':status?.temperatureCommand?.operationId===op.id&&status.temperatureCommand.refreshState==='saved'?'車況已刷新。':status?.temperatureCommand?.operationId===op.id&&status.temperatureCommand.refreshState==='partial'?'部分車況已刷新，請查看回報時間。':'車況刷新未確認，請手動讀取車況。'):'請查看最新回報。');}else if(noWrite)settingsMessage='空調已啟用，本次未寫入設定；請先關閉空調再傳送設定。';else settingsMessage='設定未確認或未完成：'+msg(op.error||op.state)+'；請先讀取車況，勿直接重送。';paintSettings();};
async function sendClimateSettings(){if(!canEdit()||climateRunning()||reportedTemp===null||hasReadTracking()||document.querySelector('dialog[open]'))return;const target=pref,patch=window.selectedClimateSettings();settingsSubmitting=true;manualClimatePending=true;paintSettings();beginClimateProgress('temperature',target);try{await command('/api/vehicle/temperature',{targetTemperatureC:target,...(patch?{climateSettings:patch}:{})});}finally{settingsSubmitting=false;paintSettings();}}
el('v732Send').onclick=sendClimateSettings;
el('v776CockpitSettings').onclick=sendClimateSettings;
if(typeof status!=='undefined'&&status)window.renderV70Extras();
})();
