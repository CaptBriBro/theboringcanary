export interface KeyRecord { wallet:string; public_key:string; signature:string }
export interface MailMessage { id:number; sender:string; recipient:string; envelope:string; created:number; size:number; plain?:string }
export interface PendingNotice { id:string; sender:string; recipient:string; created:number; expires:number; offline?:boolean }
export interface PendingOutgoing extends PendingNotice { sender_box:string; size:number; ready:boolean }
export interface DeliveryResult { id:number|string; status:'delivered'|'pending'; expires?:number }
export interface LocalEncryptionProvider {
  encrypt(sender:string,recipient:string,text:string):Promise<string>;
  decrypt(address:string,message:MailMessage):Promise<string>;
  preparePending(sender:string,recipient:string,text:string):Promise<string>;
  releasePending(sender:string,pending:PendingOutgoing):Promise<string>;
}
/** Future threshold provider: an audited adapter must supply both methods.
 * No default/mock implementation, no plaintext fallback, no production activation. */
export interface AddressEncryptionProvider {
  readonly scheme: string;
  sealForAddress(sender:string,recipient:string,plaintext:Uint8Array):Promise<string>;
  openForAddress(wallet:string,ciphertext:string):Promise<Uint8Array>;
}
