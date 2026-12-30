import { b64,bytes,canonicalAddress } from './codec';
import { encryption } from './local';
import { assertSession } from './key-store';
const ITERATIONS=600000;
// Fixed versioned KDF parameters to avoid attacker-controlled work factors on import.
async function derive(passphrase:string,salt:Uint8Array){
  if(passphrase.length<12)throw Error('Use a long, unique passphrase (at least 12 characters).');
  const material=await crypto.subtle.importKey('raw',new TextEncoder().encode(passphrase),'PBKDF2',false,['deriveKey']);
  return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',salt:new Uint8Array(salt).buffer,iterations:ITERATIONS},material,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
}
const aad=(wallet:string)=>new TextEncoder().encode('theboringcanary key backup v1\n'+wallet);
export class KeyBackupService {
  async export(wallet:string,passphrase:string){
    wallet=canonicalAddress(wallet);const pair=await encryption.identity(wallet);assertSession(wallet);
    const salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12));
    const key=await derive(passphrase,salt);
    const data=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:aad(wallet)},key,new Uint8Array(pair.secretKey).buffer);
    assertSession(wallet);return JSON.stringify({v:1,wallet,salt:b64(salt),iv:b64(iv),ciphertext:b64(new Uint8Array(data))});
  }
  async restore(wallet:string,passphrase:string,raw:string){
    wallet=canonicalAddress(wallet);assertSession(wallet);
    if(raw.length>2048)throw Error('Invalid backup size');
    const obj=JSON.parse(raw);
    if(obj.v!==1||obj.wallet!==wallet)throw Error('Backup belongs to a different wallet or version');
    const salt=bytes(obj.salt),iv=bytes(obj.iv),cipher=bytes(obj.ciphertext);
    if(salt.length!==16||iv.length!==12||cipher.length!==48)throw Error('Invalid backup');
    const key=await derive(passphrase,salt);
    const secret=await crypto.subtle.decrypt({name:'AES-GCM',iv:new Uint8Array(iv).buffer,additionalData:aad(wallet)},key,new Uint8Array(cipher).buffer);
    await encryption.identities.restore(wallet,new Uint8Array(secret));
  }
}
export const keyBackup=new KeyBackupService();
