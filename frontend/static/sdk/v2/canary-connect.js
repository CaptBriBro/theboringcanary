/* Canary Messenger v2 — public launcher only. No wallet access, storage, fetch or postMessage. */
(function () {
  'use strict';
  const script = document.currentScript;
  if (!script || !script.src) return;
  const source = new URL(script.src);
  const local = ['localhost','127.0.0.1','[::1]'].includes(source.hostname);
  if (source.protocol !== 'https:' && !(source.protocol === 'http:' && local)) return;
  const base = source.origin;
  const walletPattern = /^0x[0-9a-fA-F]{40}$/;
  const mount = (root) => {
    if (root.dataset.canaryMounted === 'true') return;
    const raw = root.getAttribute('data-recipient');
    const integration = root.getAttribute('data-integration');
    if(integration!==null&&(!/^[a-f0-9]{32}$/.test(integration)||raw!==null)){root.setAttribute('data-canary-error','invalid-integration');root.textContent='Canary Connect: invalid integration.';return;}
    const floating=root.getAttribute('data-placement')==='floating';
    const dark=root.getAttribute('data-theme')==='dark';
    const right=root.getAttribute('data-side')!=='left';
    const recipient = raw === null ? '' : raw.trim();
    if (raw !== null && (!walletPattern.test(recipient) || /^0x0{40}$/i.test(recipient))) {
      root.setAttribute('data-canary-error','invalid-recipient');
      root.textContent='Canary Messenger: invalid recipient wallet.';
      return; // Do not silently redirect to a different recipient.
    }
    const href = new URL('/messenger',base);
    if (recipient) href.searchParams.set('to',recipient.toLowerCase());
    if(integration)href.searchParams.set('integration',integration);
    const shell = document.createElement('span');
    const shadow = shell.attachShadow({mode:'closed'});
    const style = document.createElement('style');
    style.textContent = `:host{display:inline-block;max-width:100%;font-family:Arial,sans-serif;color:#111}.canary{display:inline-flex;align-items:center;gap:12px;padding:12px 16px;box-sizing:border-box;max-width:100%;border:1px solid #111;background:#ffe000;color:#111;text-decoration:none;font-size:15px;line-height:1.2;font-weight:800}.canary:hover{background:#111;color:#ffe000}.canary:focus-visible{outline:3px solid #111;outline-offset:3px}.mark{font-size:20px;flex-shrink:0}.copy{min-width:0;overflow-wrap:anywhere}.sub{display:block;font-size:10px;font-weight:500;letter-spacing:.04em;margin-top:3px}.arrow{margin-left:auto}${floating?`:host{position:fixed;bottom:calc(16px + env(safe-area-inset-bottom,0px));${right?'right':'left'}:16px;z-index:10000;max-width:calc(100vw - 32px)}.canary{box-shadow:4px 4px 0 #111}`:''}${dark?'.canary{background:#111;color:#ffe000}.canary:hover{background:#ffe000;color:#111}':''}`;
    const a = document.createElement('a');
    a.className='canary'; a.href=href.href; a.target='_blank'; a.rel='noopener noreferrer';a.setAttribute('aria-label',(recipient||integration?'Message this wallet':'Open wallet inbox')+' on theboringcanary (new tab)');
    const ns='http://www.w3.org/2000/svg';const mark=document.createElementNS(ns,'svg');mark.setAttribute('class','mark');mark.setAttribute('viewBox','0 0 32 32');mark.setAttribute('width','26');mark.setAttribute('height','26');mark.setAttribute('aria-hidden','true');const bird=document.createElementNS(ns,'path');bird.setAttribute('d','M3 23 L10 16 Q8 5 19 6 Q25 6 25 14 L30 16 L25 19 Q20 29 7 27Z');bird.setAttribute('fill','currentColor');mark.append(bird);
    const copy=document.createElement('span'); copy.className='copy';
    const label=document.createElement('span'); label.textContent=recipient||integration?'Message this wallet':'Open wallet inbox';
    const sub=document.createElement('span'); sub.className='sub';sub.textContent='THEBORINGCANARY · METAMASK';
    copy.append(label,sub);const arrow=document.createElement('span');arrow.className='arrow';arrow.textContent='↗';arrow.setAttribute('aria-hidden','true');
    a.append(mark,copy,arrow); shadow.append(style,a);
    root.replaceChildren(shell);root.dataset.canaryMounted='true';root.removeAttribute('data-canary-error');
  };
  const scan=()=>document.querySelectorAll('[data-canary-connect]').forEach(mount);
  if (document.readyState==='loading') document.addEventListener('DOMContentLoaded',scan,{once:true}); else scan();
  // SPA integrations can explicitly rescan by dispatching this event; no data is accepted from it.
  document.addEventListener('canary:connect:mount',scan);
})();
