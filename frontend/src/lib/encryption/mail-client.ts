import { api } from '../api';
import { encryption } from './local';
import { canonicalAddress } from './codec';
import { assertSession } from './key-store';
import type { DeliveryResult, PendingOutgoing, PendingNotice } from './types';

export class MailClient {
  async send(sender:string,recipient:string,text:string,allowDeferred:boolean,allowOffline=false):Promise<DeliveryResult>{
    recipient=canonicalAddress(recipient);assertSession(sender);
    if(recipient===sender)throw Error('Self messaging disabled');
    const key=await encryption.identities.directory.lookup(recipient);
    if(key){const envelope=await encryption.encrypt(sender,recipient,text);assertSession(sender);return api.request('/messages','POST',{recipient,envelope})}
    if(allowOffline){const envelope=await encryption.prepareOffline(sender,recipient,text);assertSession(sender);return api.request('/messages/offline','POST',{recipient,envelope})}
    if(!allowDeferred)throw Error('Recipient has no encryption key. Enable deferred delivery to queue a private message.');
    const sender_box=await encryption.preparePending(sender,recipient,text);assertSession(sender);
    return api.request('/messages/pending','POST',{recipient,sender_box});
  }
  outgoing(){return api.request<PendingOutgoing[]>('/messages/pending?sent=true')}
  incoming(){return api.request<PendingNotice[]>('/messages/pending')}
  async release(sender:string,m:PendingOutgoing){const recipient_box=await encryption.releasePending(sender,m);assertSession(sender);return api.request<DeliveryResult>(`/messages/pending/${m.id}/release`,'POST',{recipient_box})}
  claim(id:string){return api.request<DeliveryResult>(`/messages/pending/${id}/claim`,'POST')}
  cancel(id:string){return api.request(`/messages/pending/${id}`,'DELETE')}
  block(wallet:string){return api.request('/mail/blocks','POST',{wallet})}
  unblock(wallet:string){return api.request('/mail/blocks/'+wallet,'DELETE')}
  blocks(){return api.request<string[]>('/mail/blocks')}
}
export const mailClient=new MailClient();
