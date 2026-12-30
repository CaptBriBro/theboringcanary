import {recipientFrom} from './recipient.ts';
export const PANEL_CSP="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors https: http://localhost:* http://127.0.0.1:*; sandbox allow-popups allow-popups-to-escape-sandbox";
export const panelHeaders={ 'Content-Type':'text/html; charset=utf-8','Content-Security-Policy':PANEL_CSP,'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','X-Robots-Tag':'noindex, nofollow','Permissions-Policy':'camera=(), microphone=(), geolocation=(), payment=()' };
const idPattern=/^[a-f0-9]{32}$/;
const esc=(x:string)=>x.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
export function embedTarget(p:URLSearchParams):{path:string;kind:string;detail:string}|null {
 const keys=['to','integration','workspace','owner'];
 if(keys.some(k=>p.getAll(k).length>1))return null;
 const to=p.get('to'),integration=p.get('integration'),workspace=p.get('workspace'),owner=p.get('owner');
 if(workspace!==null||owner!==null){
  if(to!==null||integration!==null||workspace===null||!idPattern.test(workspace)||owner===null)return null;
  const parsed=recipientFrom(owner);if(parsed.invalid||!parsed.recipient)return null;
  return {path:`/business/mail/${workspace}?owner=${parsed.recipient}`,kind:'Business inbox',detail:parsed.recipient};
 }
 if(integration!==null){if(to!==null||!idPattern.test(integration))return null;return {path:`/messenger?integration=${integration}`,kind:'Registered integration',detail:'Recipient verified on the official messenger before sending.'};}
 const parsed=recipientFrom(to);if(parsed.invalid)return null;
 return parsed.recipient?{path:`/messenger?to=${parsed.recipient}`,kind:'Message a wallet',detail:parsed.recipient}:{path:'/messenger',kind:'Personal inbox',detail:'Open your universal wallet mailbox.'};
}
export function panelHTML(params:URLSearchParams,origin:string):string{
 const o=new URL(origin);if(o.origin!==origin||!(o.protocol==='https:'||(o.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(o.hostname))))throw Error('Invalid public origin');
 const target=embedTarget(params);const dark=params.get('theme')==='dark';
 const label=(params.get('label')||'Canary Connect').slice(0,48);
 const color=params.get('accent')||'';const accent=/^#[0-9a-fA-F]{6}$/.test(color)?color:'#ffe000';
 return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Canary Connect</title><style> *{box-sizing:border-box}body{margin:0;padding:16px;background:${dark?'#111':'#fafaf5'};color:${dark?'#fafaf5':'#111'};font:15px/1.45 Arial,sans-serif} .top{font-size:10px;font-weight:800;letter-spacing:.13em}h1{font-size:27px;line-height:1.04;letter-spacing:-.05em;margin:12px 0}p{margin:12px 0;overflow-wrap:anywhere}.hero{background:${accent};border:1px solid #111;padding:14px;color:#111;background-image:linear-gradient(#ffffffaa,#ffffffaa)}a{display:block;background:${dark?'#fafaf5':'#111'};color:${dark?'#111':'#ffe000'};font-weight:800;padding:12px;text-align:center;text-decoration:none;border:1px solid currentColor}a:focus-visible{outline:3px solid #777;outline-offset:3px}.small{font-size:12px}.wallet{font:12px/1.5 monospace}</style></head><body><p class="top">THEBORINGCANARY / CONNECT</p><div class="hero"><h1>${esc(label)}.</h1><p>Private wallet messaging.</p></div>${target?`<p><strong>${esc(target.kind)}</strong></p><p class="wallet">${esc(target.detail)}</p><a href="${esc(o.origin+target.path)}" target="_blank" rel="noopener noreferrer">Open secure messenger ↗</a><p class="small">Continue on ${esc(o.origin)} to connect MetaMask and send messages. This panel never asks for a signature or recovery phrase.</p>`:'<p role="alert">Invalid messaging destination. No link is available.</p>'}<p class="small">Powered by theboringcanary.</p></body></html>`;
}
