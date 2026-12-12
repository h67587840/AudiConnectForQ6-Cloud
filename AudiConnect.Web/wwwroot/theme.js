/* Local-only visual preference. No API or vehicle operations. */
(()=>{
 'use strict';
 const key='audiconnect.theme.v1', allowed=new Set(['dark','white','racing','cockpit','rssport']);
 const root=document.documentElement;
 let active='rssport';
 try{const stored=localStorage.getItem(key);if(allowed.has(stored))active=stored;}catch{}
 root.dataset.theme=active;
 function sync(){for(const button of document.querySelectorAll('[data-theme-choice]'))button.setAttribute('aria-pressed',String(button.dataset.themeChoice===active));}
 function select(value){if(!allowed.has(value))return;active=value;root.dataset.theme=value;sync();try{localStorage.setItem(key,value);}catch{}document.dispatchEvent(new CustomEvent('audi-theme-change',{detail:{theme:value}}));}
 window.audiSelectTheme=select;
 function init(){sync();for(const button of document.querySelectorAll('[data-theme-choice]'))button.addEventListener('click',()=>select(button.dataset.themeChoice));}
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
 window.addEventListener('storage',event=>{if(event.key!==key)return;active=allowed.has(event.newValue)?event.newValue:'rssport';root.dataset.theme=active;sync();document.dispatchEvent(new CustomEvent('audi-theme-change',{detail:{theme:active}}));});
})();
