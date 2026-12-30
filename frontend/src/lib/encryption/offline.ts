import { verifyMessage } from 'ethers';
import { wallet } from '../wallet';
import { assertSession } from './key-store';
import { sealOffline,openOffline,senderStatement } from './offline-crypto';
import type { Authority,OfflineCipher,ReleaseRequest } from './offline-crypto';
function authorities():Authority[]{
  const env=import.meta.env;
  if(env.VITE_OFFLINE_MAIL_EXPERIMENTAL!=='true')throw Error('Experimental offline delivery disabled in this client');
  const nodes=[{url:env.VITE_OFFLINE_AGENT_A_URL,spki:env.VITE_OFFLINE_AGENT_A_SPKI},{url:env.VITE_OFFLINE_AGENT_B_URL,spki:env.VITE_OFFLINE_AGENT_B_SPKI}];
  for(const n of nodes){const url=new URL(n.url);if((url.protocol!=='https:'&&!(url.protocol==='http:'&&['localhost','127.0.0.1'].includes(url.hostname)))||url.username||url.password||url.pathname!=='/'||url.search||url.hash||!n.spki)throw Error('Invalid authority configuration');n.url=url.origin;}
  if(nodes[0].url===nodes[1].url)throw Error('Distinct authority origins required');return nodes;
}
export function offlineAvailable(){try{authorities();return true}catch{return false}}
export function sealForOffline(sender:string,recipient:string,data:Uint8Array){assertSession(sender);return sealOffline(authorities(),sender,recipient,data)}
export async function openForOffline(sender:string,recipient:string,cipher:OfflineCipher){
  assertSession(recipient);
  const result=await openOffline(authorities(),sender,recipient,cipher,async text=>{assertSession(recipient);const sig=await wallet.sign(text);assertSession(recipient);if(verifyMessage(text,sig).toLowerCase()!==recipient)throw Error('Signature wallet mismatch');return sig},async(url:string,req:ReleaseRequest)=>{assertSession(recipient);const response=await fetch(url+'/release',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(req),credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(15000)});assertSession(recipient);if(!response.ok)throw Error('Release authority refused or unavailable');const body=await response.json();return body.box});
  assertSession(recipient);return result;
}

export async function verifyOfflineSender(sender:string,recipient:string,senderBox:string,off:OfflineCipher,signature:string){
  if(verifyMessage(await senderStatement(sender,recipient,senderBox,off),signature).toLowerCase()!==sender)throw Error('Invalid offline sender signature');
}
export async function signOfflineSender(sender:string,recipient:string,senderBox:string,off:OfflineCipher){
  assertSession(sender);const signature=await wallet.sign(await senderStatement(sender,recipient,senderBox,off));assertSession(sender);
  await verifyOfflineSender(sender,recipient,senderBox,off,signature);assertSession(sender);return signature;
}
