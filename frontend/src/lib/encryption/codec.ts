export function canonicalAddress(value:string):string {
  if(!/^0x[0-9a-f]{40}$/i.test(value)||/^0x0{40}$/i.test(value)) throw Error('Enter a valid EVM wallet address');
  return value.toLowerCase();
}
export const b64=(b:Uint8Array)=>btoa(String.fromCharCode(...b));
export const bytes=(s:string)=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
const enc=new TextEncoder();
const dec=new TextDecoder('utf-8',{fatal:true});
const header=(sender:string,recipient:string)=>`canary-mail-v2\n${canonicalAddress(sender)}\n${canonicalAddress(recipient)}\n`;
export function payload(sender:string,recipient:string,text:string):Uint8Array {
  const body=enc.encode(text);
  if(!text.trim()||body.length>4096)throw Error('Message must contain 1–4096 UTF-8 bytes');
  return enc.encode(header(sender,recipient)+text);
}
export function readPayload(sender:string,recipient:string,data:Uint8Array):string {
  const text=dec.decode(data), prefix=header(sender,recipient);
  if(!text.startsWith(prefix))throw Error('Encrypted message address binding does not match');
  const result=text.slice(prefix.length);
  if(!result.trim()||enc.encode(result).length>4096)throw Error('Invalid encrypted message size');
  return result;
}
