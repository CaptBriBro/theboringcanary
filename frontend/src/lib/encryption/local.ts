import nacl from 'tweetnacl';
import { sealForOffline,openForOffline,signOfflineSender,verifyOfflineSender } from './offline';
import { b64, bytes, payload, readPayload, canonicalAddress } from './codec';
import { IdentityService, assertSession } from './key-store';
import type { LocalEncryptionProvider, MailMessage, PendingOutgoing } from './types';

export class EncryptionService implements LocalEncryptionProvider {
  constructor(public identities=new IdentityService()){}
  identity(address:string){return this.identities.identity(address)}
  async publicKey(address:string){const k=await this.identities.directory.lookup(address);if(!k)throw Error('Recipient encryption key unavailable');return bytes(k.public_key)}
  private pack(data:Uint8Array, key:Uint8Array, secret:Uint8Array){
    const nonce=nacl.randomBytes(24);return b64(new Uint8Array([...nonce,...nacl.box(data,nonce,key,secret)]));
  }
  private unpack(box:string,key:Uint8Array,secret:Uint8Array){
    const data=bytes(box);if(data.length<40||data.length>4400)throw Error('Invalid ciphertext');
    const result=nacl.box.open(data.slice(24),data.slice(0,24),key,secret);if(!result)throw Error('Cannot decrypt');return result;
  }
  async encrypt(sender:string,recipient:string,text:string){
    sender=canonicalAddress(sender);recipient=canonicalAddress(recipient);const data=payload(sender,recipient,text);
    const own=await this.identity(sender), other=await this.publicKey(recipient);assertSession(sender);
    return JSON.stringify({v:2,sender:this.pack(data,own.publicKey,own.secretKey),recipient:this.pack(data,other,own.secretKey)});
  }
  async preparePending(sender:string,recipient:string,text:string){
    const data=payload(sender,recipient,text),own=await this.identity(sender);assertSession(sender);
    return this.pack(data,own.publicKey,own.secretKey);
  }
  async releasePending(sender:string,pending:PendingOutgoing){
    if(pending.sender!==sender)throw Error('Pending message belongs to another wallet');
    const own=await this.identity(sender), other=await this.publicKey(pending.recipient);assertSession(sender);
    const data=this.unpack(pending.sender_box,own.publicKey,own.secretKey);
    readPayload(sender,pending.recipient,data);return this.pack(data,other,own.secretKey);
  }
  async prepareOffline(sender:string,recipient:string,text:string){
    const data=payload(sender,recipient,text),own=await this.identity(sender);assertSession(sender);
    const offline=await sealForOffline(sender,recipient,data);assertSession(sender);
    const senderBox=this.pack(data,own.publicKey,own.secretKey),signature=await signOfflineSender(sender,recipient,senderBox,offline);assertSession(sender);
    return JSON.stringify({v:3,sender:senderBox,offline,signature});
  }
  async decrypt(address:string,m:MailMessage){
    if(address!==m.sender&&address!==m.recipient)throw Error('Not your message');
    const env=JSON.parse(m.envelope);
    if(env.v===3){
      await verifyOfflineSender(m.sender,m.recipient,env.sender,env.offline,env.signature);assertSession(address);
      if(address===m.recipient){const data=await openForOffline(m.sender,m.recipient,env.offline);assertSession(address);return readPayload(m.sender,m.recipient,data)}
      const own=await this.identity(address);assertSession(address);return readPayload(m.sender,m.recipient,this.unpack(env.sender,own.publicKey,own.secretKey));
    }
    const own=await this.identity(address), sent=m.sender===address, pub=sent?own.publicKey:await this.publicKey(m.sender);assertSession(address);if(env.v!==undefined&&env.v!==2)throw Error('Unsupported encryption version');
    const data=this.unpack(env[sent?'sender':'recipient'],pub,own.secretKey);
    return env.v===2?readPayload(m.sender,m.recipient,data):new TextDecoder('utf-8',{fatal:true}).decode(data);
  }
}
export const encryption=new EncryptionService();
