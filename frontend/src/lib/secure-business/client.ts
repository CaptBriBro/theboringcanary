import nacl from 'tweetnacl';
import {verifyMessage} from 'ethers';
import {api} from '../api';
import {wallet} from '../wallet';
import {encryption} from '../encryption/local';
import {assertSession} from '../encryption/key-store';
import {b64,bytes,canonicalAddress} from '../encryption/codec';
import {statement,sha,hex,encryptBody,decryptBody,type Roster,type Unsigned,type Envelope} from './protocol';
export type Directory={name:string;roster:Roster;signature:string;team:boolean};
export type Entry={envelope:Envelope;created:number};
const path=(id:string)=>{if(!/^[a-f0-9]{32}$/.test(id))throw Error('Invalid workspace');return '/me/business-mail/'+id};
function verify(address:string,message:string,signature:string){if(verifyMessage(message,signature).toLowerCase()!==address)throw Error('Invalid wallet signature')}
export class SecureBusinessClient {
 async validateRoster(actor:string,id:string,r:Roster,expectedOwner:string){
  if(r.workspace!==id||r.owner!==canonicalAddress(expectedOwner)||!Number.isSafeInteger(r.version)||r.version<1||!r.keys[r.owner]||Object.keys(r.keys).length>21)throw Error('Invalid workspace roster');
  for(const [address,key] of Object.entries(r.keys)){if(canonicalAddress(address)!==address||b64(await encryption.publicKey(address))!==key)throw Error('Team key mismatch')}
  assertSession(actor);
 }
 async draft(actor:string,id:string){await encryption.identity(actor);const r=await api.request<Roster>(path(id)+'/draft');await this.validateRoster(actor,id,r,actor);return r}
 async publish(actor:string,id:string,r:Roster){await this.validateRoster(actor,id,r,actor);const text=await statement('roster',r),signature=await wallet.sign(text);assertSession(actor);verify(actor,text,signature);return api.request(path(id)+'/roster','POST',{roster:r,signature})}
 async directory(actor:string,id:string,owner:string){const d=await api.request<Directory>(path(id)+'/directory');await this.validateRoster(actor,id,d.roster,owner);verify(owner,await statement('roster',d.roster),d.signature);assertSession(actor);return d}
 async send(actor:string,id:string,owner:string,peer:string,text:string){
  actor=canonicalAddress(actor);peer=canonicalAddress(peer);assertSession(actor);
  const own=await encryption.identity(actor),d=await this.directory(actor,id,owner),r=d.roster;
  if(r.keys[peer]||(!r.keys[actor]&&actor!==peer))throw Error('Invalid conversation participant');
  const all={...r.keys,[peer]:b64(await encryption.publicKey(peer))};
  const meta={id:hex(crypto.getRandomValues(new Uint8Array(16))),workspace:id,version:r.version,peer,sender:actor};
  const key=nacl.randomBytes(32);let unsigned:Unsigned;
  try{const wraps:Record<string,string>={};for(const [address,pub] of Object.entries(all)){const nonce=nacl.randomBytes(24);wraps[address]=b64(new Uint8Array([...nonce,...nacl.box(key,nonce,bytes(pub),own.secretKey)]))}
   unsigned={...meta,wraps,key_hash:await sha(key),ciphertext:b64(await encryptBody(key,meta,text))};
  }finally{key.fill(0)}
  assertSession(actor);const prompt=await statement('message',unsigned),signature=await wallet.sign(prompt);assertSession(actor);verify(actor,prompt,signature);
  return api.request(path(id)+'/messages','POST',{...unsigned,signature});
 }
 async list(actor:string,id:string,peer?:string,offset=0){assertSession(actor);const q=new URLSearchParams({offset:String(offset)});if(peer)q.set('peer',canonicalAddress(peer));return api.request<{items:Entry[];next_offset:number|null}>(path(id)+'/messages?'+q)}
 async decrypt(actor:string,id:string,e:Envelope){
  assertSession(actor);if(e.workspace!==id||!e.wraps[actor])throw Error('Message not available for this wallet');
  const {signature,...unsigned}=e;verify(e.sender,await statement('message',unsigned),signature);
  const own=await encryption.identity(actor),sender=await encryption.publicKey(e.sender),wrap=bytes(e.wraps[actor]);if(wrap.length!==72)throw Error('Invalid key wrap');
  const key=nacl.box.open(wrap.slice(24),wrap.slice(0,24),sender,own.secretKey);if(!key)throw Error('Cannot open message key');
  try{const text=await decryptBody(key,unsigned,bytes(e.ciphertext));assertSession(actor);return text}finally{key.fill(0)}
 }
 async purge(actor:string,id:string,mid:string){assertSession(actor);if(!/^[a-f0-9]{32}$/.test(mid))throw Error('Invalid message id');return api.request(path(id)+'/messages/'+mid,'DELETE')}
}
export const secureBusiness=new SecureBusinessClient();
