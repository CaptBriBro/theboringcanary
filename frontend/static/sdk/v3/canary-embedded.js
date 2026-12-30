/* Canary Embedded v3: public panel only. No wallet access, storage, postMessage or token exchange. */
(function(){'use strict';
 const script=document.currentScript;if(!script?.src)return;
 const url=new URL(script.src);if(url.protocol!=='https:'&&!(url.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(url.hostname)))return;
 const origin=url.origin, wallet=/^0x[0-9a-fA-F]{40}$/,id=/^[a-f0-9]{32}$/;
 const validWallet=v=>wallet.test(v||'')&&!/^0x0{40}$/i.test(v);
 function mount(root){if(root.dataset.canaryMounted==='true')return;
  const get=k=>root.getAttribute('data-'+k),to=get('recipient'),integration=get('integration'),workspace=get('workspace'),owner=get('owner');
  let path='/messenger';const p=new URL('/embed/panel',origin);
  const bad=()=>{root.dataset.canaryError='invalid-target';root.textContent='Canary Connect: invalid destination.'};
  if(workspace!==null||owner!==null){if(to!==null||integration!==null||!id.test(workspace||'')||!validWallet(owner))return bad();p.searchParams.set('workspace',workspace);p.searchParams.set('owner',owner.toLowerCase());path='/business/mail/'+workspace+'?owner='+owner.toLowerCase();}
  else if(integration!==null){if(to!==null||!id.test(integration))return bad();p.searchParams.set('integration',integration);path+='?integration='+integration;}
  else if(to!==null){if(!validWallet(to))return bad();p.searchParams.set('to',to.toLowerCase());path+='?to='+to.toLowerCase();}
  const dark=get('theme')==='dark',left=get('side')==='left',inline=get('placement')==='inline',label=(get('label')||'Message us').slice(0,48),accent=/^#[0-9a-fA-F]{6}$/.test(get('accent')||'')?get('accent'):'#ffe000';
  p.searchParams.set('theme',dark?'dark':'yellow');p.searchParams.set('label',label);p.searchParams.set('accent',accent);
  const host=document.createElement('span'),shadow=host.attachShadow({mode:'closed'}),style=document.createElement('style');
  style.textContent=`:host{font:15px Arial,sans-serif;display:inline-block;max-width:100%;${inline?'':`position:fixed;${left?'left':'right'}:16px;bottom:calc(16px + env(safe-area-inset-bottom,0px));z-index:10000;`}}button,a{font:inherit;font-weight:800;padding:12px 16px;border:1px solid #111;cursor:pointer;background:${dark?'#111':accent};color:${dark?'#ffe000':'#111'};box-shadow:3px 3px #111;text-decoration:none}button:focus-visible,a:focus-visible{outline:3px solid #777;outline-offset:3px}.panel{width:min(350px,calc(100vw - 32px));background:#fafaf5;border:1px solid #111;margin-bottom:8px;box-shadow:3px 3px #111}.bar{display:flex;align-items:center;justify-content:space-between;padding:8px;color:#111;font-size:12px;font-weight:800}.bar button{padding:4px 8px;box-shadow:none;background:#fff;color:#111}.panel iframe{display:block;width:100%;height:min(380px,calc(100dvh - 180px));border:0}.panel a{display:block;font-size:12px;box-shadow:none;text-align:center;background:#fff;color:#111}.panel[hidden]{display:none}`;
  const panel=document.createElement('div');panel.className='panel';panel.hidden=true;panel.id='canary-panel';
  const bar=document.createElement('div');bar.className='bar';const title=document.createElement('span');title.textContent='CANARY CONNECT / PUBLIC PANEL';const close=document.createElement('button');close.type='button';close.textContent='×';close.setAttribute('aria-label','Close Canary panel');bar.append(title,close);
  const fallback=document.createElement('a');fallback.href=new URL(path,origin).href;fallback.target='_blank';fallback.rel='noopener noreferrer';fallback.textContent='Open messenger directly ↗';
  const toggle=document.createElement('button');toggle.type='button';toggle.textContent=label+' ↗';toggle.setAttribute('aria-expanded','false');toggle.setAttribute('aria-controls',panel.id);
  let frame=null;function show(open){panel.hidden=!open;toggle.setAttribute('aria-expanded',String(open));if(open){frame=document.createElement('iframe');frame.title='Canary Connect public messaging panel';frame.setAttribute('sandbox','allow-popups allow-popups-to-escape-sandbox');frame.referrerPolicy='no-referrer';frame.src=p.href;panel.insertBefore(frame,fallback);close.focus();}else{frame?.remove();frame=null;toggle.focus();}}
  toggle.addEventListener('click',()=>show(panel.hidden));close.addEventListener('click',()=>show(false));shadow.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden)show(false)});
  panel.append(bar,fallback);shadow.append(style,panel,toggle);root.replaceChildren(host);root.dataset.canaryMounted='true';delete root.dataset.canaryError;
 }
 const scan=()=>document.querySelectorAll('[data-canary-embedded]').forEach(mount);if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',scan,{once:true});else scan();document.addEventListener('canary:embedded:mount',scan);
})();
