import nacl from 'tweetnacl';
import { get } from 'svelte/store';
import { verifyMessage } from 'ethers';
import { api, ApiError, session } from '../api';
import { wallet } from '../wallet';
import { b64, bytes, canonicalAddress } from './codec';
import type { KeyRecord } from './types';

export function assertSession(address:string) {
  if(get(session)?.wallet!==address)throw Error('Wallet session changed; reconnect');
}
export class IndexedKeyStore {
  private async request<T>(mode:IDBTransactionMode,run:(s:IDBObjectStore)=>IDBRequest<T>):Promise<T> {
    return new Promise((resolve,reject)=>{
      const r=indexedDB.open('canary-keys',1);
      r.onupgradeneeded=()=>{if(!r.result.objectStoreNames.contains('keys'))r.result.createObjectStore('keys')};
      r.onerror=()=>reject(r.error);
      r.onsuccess=()=>{
        const db=r.result;
        try {
          const tx=db.transaction('keys',mode), q=run(tx.objectStore('keys'));
          tx.oncomplete=()=>{db.close();resolve(q.result)};
          tx.onabort=tx.onerror=()=>{db.close();reject(tx.error??Error('Key storage failed'))};
        }catch(e){db.close();reject(e)}
      };
    });
  }
  get(address:string):Promise<Uint8Array|undefined>{return this.request('readonly',s=>s.get(address))}
  async add(address:string,secret:Uint8Array):Promise<Uint8Array>{
    try{await this.request('readwrite',s=>s.add(secret,address));return secret}
    catch(e){const existing=await this.get(address);if(existing)return existing;throw e}
  }
}
export class WalletKeyDirectory {
  async lookup(address:string):Promise<KeyRecord|null>{
    address=canonicalAddress(address);
    try {
      const k=await api.request<KeyRecord>('/keys/'+address);
      const raw=bytes(k.public_key);
      if(k.wallet!==address||raw.length!==32||!raw.some(x=>x!==0)||b64(raw)!==k.public_key||verifyMessage(this.statement(address,k.public_key),k.signature).toLowerCase()!==address)throw Error('Invalid wallet encryption key signature');
      return k;
    }catch(e){if(e instanceof ApiError&&e.status===404)return null;throw e}
  }
  statement(address:string,pub:string){return `theboringcanary encryption key v1\n${address}\n${pub}`}
}
export class IdentityService {
  constructor(private store=new IndexedKeyStore(),public directory=new WalletKeyDirectory()){}
  async identity(address:string){
    address=canonicalAddress(address);assertSession(address);
    const record=await this.directory.lookup(address);assertSession(address);
    let secret=await this.store.get(address);
    if(!secret){
      if(record)throw Error('Encryption key exists on another device. Restore your encrypted key backup; never replace the existing key.');
      // Persist FIRST. If signing or network fails, retry using the same key.
      secret=await this.store.add(address,nacl.box.keyPair().secretKey);
    }
    if(secret.length!==32)throw Error('Invalid local key');
    const pair=nacl.box.keyPair.fromSecretKey(secret), pub=b64(pair.publicKey);
    if(record){if(record.public_key!==pub)throw Error('Local key does not match the wallet key. Restore the original backup.');return pair}
    assertSession(address);
    const signature=await wallet.sign(this.directory.statement(address,pub));
    assertSession(address);
    if(verifyMessage(this.directory.statement(address,pub),signature).toLowerCase()!==address)throw Error('Signature wallet mismatch');
    await api.request('/keys','POST',{public_key:pub,signature});
    return pair;
  }
  async restore(address:string,secret:Uint8Array){
    address=canonicalAddress(address);assertSession(address);
    const record=await this.directory.lookup(address);
    if(!record||secret.length!==32||record.public_key!==b64(nacl.box.keyPair.fromSecretKey(secret).publicKey))throw Error('Backup does not match the registered wallet key');
    assertSession(address);
    const saved=await this.store.add(address,secret);
    if(b64(saved)!==b64(secret))throw Error('A different local key already exists. Use a fresh browser profile to restore safely.');
  }
}
