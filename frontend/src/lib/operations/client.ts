import { api } from '$lib/api';
export interface GenerationJob {
  id:string; order_id:string; status:'queued'|'running'|'complete'|'uncertain'|'cancelled'; artwork_id:string|null;
  created:number; started:number|null; finished:number|null; refunded:boolean; error_code:string|null; estimated_usd_micros:number; owner?:string;
}
export interface ArtworkRequest {x:number;y:number;w:number;h:number;prompt:string;title:string;caption:string}
export class OperationsClient {
  async generate(wallet:string,order:string,body:ArtworkRequest) {
    const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(body)));
    const fingerprint=Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
    const slot=`canary:ai:${wallet}:${order}:${fingerprint}`;
    // Refuse to submit when retry state cannot be saved, instead of risking duplicate charges.
    let key=sessionStorage.getItem(slot);if(!key){key=crypto.randomUUID();sessionStorage.setItem(slot,key)}
    const job=await api.request<GenerationJob>(`/studio/orders/${order}/generate`,'POST',{...body,request_key:key});
    sessionStorage.removeItem(slot);return job;
  }
  jobs(order:string){return api.request<GenerationJob[]>('/studio/jobs?order_id='+encodeURIComponent(order))}
  cancel(id:string){return api.request<GenerationJob>(`/studio/jobs/${id}/cancel`,'POST')}
  overview(){return api.request('/admin/operations')}
  update(policy:unknown){return api.request('/admin/operations','PATCH',policy)}
  allJobs(){return api.request<GenerationJob[]>('/admin/operations/generations')}
  refund(id:string,reason:string){return api.request(`/admin/operations/generations/${id}/refund`,'POST',{reason})}
  events(){return api.request('/admin/operations/events')}
  payments(){return api.request('/admin/operations/payments')}
}
export const operations=new OperationsClient();
