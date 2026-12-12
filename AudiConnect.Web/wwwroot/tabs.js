"use strict";
(() => {
  const list = document.querySelector('.dashboard-tabs');
  if (!list) return;
  const tabs = Array.from(list.querySelectorAll('[role="tab"]'));
  const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
  if (!tabs.length || panels.some(panel => !panel)) return;
  const feedback = document.getElementById('tabFeedback');
  const sources = ['message', 'opInfo'].map(id => document.getElementById(id)).filter(Boolean);
  const group = document.getElementById('recordsDropdown');
  const toggle = document.getElementById('recordsToggle');
  const menu = document.getElementById('recordsMenu');
  const label = document.getElementById('recordsLabel');
  const recordTabs = tabs.filter(tab => menu?.contains(tab));
  const isRecord = tab => recordTabs.includes(tab);
  const primaryTabs = tabs.filter(tab => !isRecord(tab));
  const visibleEntries = [...primaryTabs, toggle].filter(Boolean);
  let active = 0;
  function updateFeedback() {
    if (!feedback) return;
    const text = sources.filter(el => el.id !== 'opInfo' && !el.classList.contains('v758-read-status-hidden')).map(el => el.textContent.trim()).filter(Boolean).join('\n');
    feedback.hidden = active === 0 || !text;
    if (feedback.textContent !== text) feedback.textContent = text;
  }
  function setMenu(open, focus = false) {
    if (!menu || !toggle) return;
    menu.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    recordTabs.forEach(tab => { tab.tabIndex = open ? 0 : -1; });
    if (focus) {
      if (open) (recordTabs.find(tab => tab === tabs[active]) || recordTabs[0])?.focus();
      else toggle.focus();
    }
  }
  function select(index, focus = false) {
    active = index;
    const current = tabs[active];
    const inside = isRecord(current);
    const restoreFocus = !!menu?.contains(document.activeElement);
    tabs.forEach((tab, i) => {
      const selected = i === active;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected && !isRecord(tab) ? 0 : -1;
      if (panels[i].hidden !== !selected) panels[i].hidden = !selected;
    });
    if (group && label && toggle) {
      group.dataset.active = String(inside);
      label.textContent = '更多功能';
      toggle.setAttribute('aria-label', inside ? '更多功能，目前：'+current.textContent.trim() : '更多功能');
      toggle.title = inside ? '目前：'+current.textContent.trim() : '展開更多功能';
      setMenu(false);
    }
    document.getElementById('v709Home').hidden = current.getAttribute('aria-controls') === 'vehicle';
    updateFeedback();
    if (focus || restoreFocus) (inside ? toggle : current)?.focus();
  }
  function moveVisible(event, entry) {
    const index = visibleEntries.indexOf(entry);
    let next;
    switch (event.key) {
      case 'ArrowRight': next = (index + 1) % visibleEntries.length; break;
      case 'ArrowLeft': next = (index + visibleEntries.length - 1) % visibleEntries.length; break;
      case 'Home': next = 0; break;
      case 'End': next = visibleEntries.length - 1; break;
      default: return;
    }
    event.preventDefault();
    const target = visibleEntries[next];
    if (target === toggle) { setMenu(false); toggle.focus(); }
    else select(tabs.indexOf(target), true);
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => select(i, isRecord(tab)));
    tab.addEventListener('keydown', event => {
      if (isRecord(tab) && !menu.hidden) {
        const j = recordTabs.indexOf(tab);
        let next;
        switch (event.key) {
          case 'ArrowDown': next = (j+1)%recordTabs.length; break;
          case 'ArrowUp': next = (j+recordTabs.length-1)%recordTabs.length; break;
          case 'Home': next = 0; break;
          case 'End': next = recordTabs.length-1; break;
          default: return;
        }
        event.preventDefault(); recordTabs[next].focus();
      } else moveVisible(event, tab);
    });
  });
  if (group && toggle && menu) {
    toggle.addEventListener('click', () => setMenu(menu.hidden, false));
    toggle.addEventListener('keydown', event => {
      if (['ArrowDown','ArrowUp'].includes(event.key)) {
        event.preventDefault(); setMenu(true, true);
        if (event.key==='ArrowUp') recordTabs[recordTabs.length-1]?.focus();
      } else moveVisible(event, toggle);
    });
    group.addEventListener('keydown', event => {
      if(event.key==='Escape' && !menu.hidden){event.preventDefault();setMenu(false,true);}
    });
    document.addEventListener('click', event => {
      if (!menu.hidden && !group.contains(event.target)) setMenu(false, menu.contains(document.activeElement));
    });
    group.addEventListener('focusout', event => {
      if (!menu.hidden && event.relatedTarget && !group.contains(event.relatedTarget)) setMenu(false);
    });
  }
  function fromHash() {
    const aliases = {'#smart':'#vehicle','#remote':'#climatecenter','#v70ClimateControl':'#climatecenter','#vehicleClimateSection':'#climatecenter','#details':'#guard','#energy':'#batterycenter','#energyCost':'#batterycenter','#energyHistory':'#batterycenter'};
    const hash = aliases[location.hash] || location.hash;
    const index = panels.findIndex(panel => '#' + panel.id === hash);
    select(index < 0 ? 0 : index);
    if (location.hash === '#smart') document.getElementById('smart')?.scrollIntoView({block:'start'});
    if (hash === '#batterycenter' && location.hash !== hash) {
      const target = document.getElementById(location.hash.slice(1));
      target?.scrollIntoView({block:'start'});
    }
  }
  window.addEventListener('hashchange', fromHash);
  const observer = new MutationObserver(updateFeedback);
  sources.forEach(el => observer.observe(el, {childList: true, characterData: true, subtree: true, attributes:true, attributeFilter:['class']}));
  fromHash();
})();
