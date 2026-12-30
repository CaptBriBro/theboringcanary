import { api } from '$lib/api';
export type Workspace={id:string;name:string;owner:string;role:'owner'|'manager'|'operator';status:'active'|'invited'};
export type Member={wallet:string;role:'owner'|'manager'|'operator';status:'active'|'invited'|'revoked'};
export type Ticket={id:string;peer:string;assignee:string|null;status:'open'|'closed';created:number;updated:number};
export class BusinessClient {
  list(){return api.request<Workspace[]>('/me/business')}
  create(name:string){return api.request<Workspace>('/me/business','POST',{name})}
  path(id:string,suffix:string){return `/me/business/${encodeURIComponent(id)}${suffix}`}
  members(id:string){return api.request<Member[]>(this.path(id,'/members'))}
  invite(id:string,wallet:string,role:string){return api.request(this.path(id,'/members'),'POST',{wallet,role})}
  respond(id:string,accept:boolean){return api.request(this.path(id,'/respond'),'POST',{accept})}
  revoke(id:string,wallet:string){return api.request(this.path(id,'/members/'+encodeURIComponent(wallet)),'DELETE')}
  leave(id:string){return api.request(this.path(id,'/leave'),'POST')}
  tickets(id:string){return api.request<Ticket[]>(this.path(id,'/tickets'))}
  share(id:string,peer:string){return api.request<Ticket>(this.path(id,'/tickets'),'POST',{peer,confirm_share:true})}
  assign(id:string,tid:string,wallet:string|null){return api.request(this.path(id,'/tickets/'+encodeURIComponent(tid)+'/assign'),'PATCH',{wallet})}
  status(id:string,tid:string,status:string){return api.request(this.path(id,'/tickets/'+encodeURIComponent(tid)+'/status'),'PATCH',{status})}
  remove(id:string,tid:string){return api.request(this.path(id,'/tickets/'+encodeURIComponent(tid)),'DELETE')}
}
export const business=new BusinessClient();
