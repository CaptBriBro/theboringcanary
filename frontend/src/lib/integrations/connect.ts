import {recipientFrom} from './recipient.ts';
export type MessengerTarget={recipient:string;invalid:boolean;partner:{domain:string;label:string}|null};
export async function resolveMessenger(params:URLSearchParams,lookup:(id:string)=>Promise<unknown>):Promise<MessengerTarget>{
 const values=params.getAll('to'),ids=params.getAll('integration');
 const invalid={recipient:'',invalid:true,partner:null};
 if(values.length>1||ids.length>1||(ids.length&&values.length))return invalid;
 if(!ids.length)return {...recipientFrom(values[0]??null),partner:null};
 if(!/^[a-f0-9]{32}$/.test(ids[0]))return invalid;
 try{
   const p=await lookup(ids[0]) as {recipient?:unknown;domain?:unknown;label?:unknown}|null;
   if(!p||typeof p.recipient!=='string'||typeof p.domain!=='string'||typeof p.label!=='string')return invalid;
   const parsed=recipientFrom(p.recipient);
   if(parsed.invalid||!parsed.recipient)return invalid;
   return {...parsed,partner:{domain:p.domain,label:p.label}};
 }catch{return invalid;}
}
