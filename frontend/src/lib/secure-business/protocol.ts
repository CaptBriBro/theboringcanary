export type Roster={workspace:string;owner:string;version:number;keys:Record<string,string>};
export type Unsigned={id:string;workspace:string;version:number;peer:string;sender:string;ciphertext:string;wraps:Record<string,string>;key_hash:string};
export type Envelope=Unsigned&{signature:string};
export function canonical(value:unknown):string {
 if(typeof value==='string'){if(!/^[\x20-\x7e]*$/.test(value))throw Error('Non-ASCII wire field');return JSON.stringify(value)}
 if(typeof value==='number'&&Number.isSafeInteger(value)&&value>=0)return String(value);
 if(value&&typeof value==='object'&&!Array.isArray(value)){const obj=value as Record<string,unknown>;return '{'+Object.keys(obj).sort().map(k=>canonical(k)+':'+canonical(obj[k])).join(',')+'}'}
 throw Error('Invalid wire field');
}
export const hex=(data:Uint8Array)=>Array.from(data,x=>x.toString(16).padStart(2,'0')).join('');
export const sha=async(data:Uint8Array)=>hex(new Uint8Array(await crypto.subtle.digest('SHA-256',new Uint8Array(data))));
export async function statement(kind:'roster'|'message',value:Roster|Unsigned){return `theboringcanary business mail ${kind} v1\n${await sha(new TextEncoder().encode(canonical(value)))}`}
export function context(e:Pick<Unsigned,'workspace'|'version'|'id'|'sender'|'peer'>){return new TextEncoder().encode(canonical({workspace:e.workspace,version:e.version,id:e.id,sender:e.sender,peer:e.peer}))}
export async function encryptBody(key:Uint8Array,metadata:Pick<Unsigned,'workspace'|'version'|'id'|'sender'|'peer'>,text:string){
 const data=new TextEncoder().encode(text);if(!text.trim()||data.length>4096)throw Error('Message must contain 1–4096 UTF-8 bytes');
 const iv=crypto.getRandomValues(new Uint8Array(12));const k=await crypto.subtle.importKey('raw',new Uint8Array(key),'AES-GCM',false,['encrypt']);
 return new Uint8Array([...iv,...new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:context(metadata)},k,data))]);
}
export async function decryptBody(key:Uint8Array,metadata:Unsigned,cipher:Uint8Array){
 if(await sha(key)!==metadata.key_hash)throw Error('Message key commitment mismatch');
 const k=await crypto.subtle.importKey('raw',new Uint8Array(key),'AES-GCM',false,['decrypt']);
 const text=new TextDecoder('utf-8',{fatal:true}).decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:cipher.slice(0,12),additionalData:context(metadata)},k,cipher.slice(12)));
 if(!text.trim()||new TextEncoder().encode(text).length>4096)throw Error('Invalid message size');return text;
}
