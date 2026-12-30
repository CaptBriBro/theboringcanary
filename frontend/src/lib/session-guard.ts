// A wallet event can invalidate an in-flight sign-in even if the account later switches back.
export class SessionGuard {
  private epoch=0;
  snapshot(){return this.epoch}
  invalidate(){this.epoch++}
  assert(ticket:number){if(ticket!==this.epoch)throw Error('Wallet changed during sign in; reconnect')}
}
export const sessionGuard=new SessionGuard();
