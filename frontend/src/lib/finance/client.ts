import { api, origin, session } from '$lib/api';
import { get } from 'svelte/store';
import { reportQuery } from './format';
export interface CurrencyGroup {chain_id:number;token:string;treasury:string;allocated_units:string;review_units:string;orders:number;review_count:number;pixels:number;wallets:number;average_order_units:string|null;referred_wallets:number;referred_units:string;not_required_finality_count:number;daily:{day:string;allocated_units:string;review_units:string}[];bands:{band:number;units:string;orders:number}[]}
export interface FinanceReport {
 start:string;end:string;currency_groups:CurrencyGroup[];
 ai:{started:number;estimated_started_usd_micros:string;queued_estimate_usd_micros_all_time:string;legacy_jobs_without_estimate:number;actual_cost_usd_micros:string|null;status_counts:Record<string,number>};
 wall:{available:boolean;reason?:string;sold_pixels?:number;unsold_pixels?:number;occupancy_multiplier_percent?:number;remaining_raw_quote_units?:string};
 recent_orders:{id:string;day:string;chain_id:number;token:string;treasury:string;status:string;received_units:string;lifetime_started_jobs:number;lifetime_estimated_ai_usd_micros:string}[];
 legacy_missing_evidence_all_time:number;growth_events:Record<string,number>;credits_balance_all_time:number;
}
export class FinanceClient {
 report(start:string,end:string){return api.request<FinanceReport>('/admin/finance?'+reportQuery(start,end));}
 async download(start:string,end:string,commerce=false){
  const auth=get(session);if(!auth?.admin)throw Error('Administrator wallet required');
  const check=()=>{if(get(session)?.token!==auth.token)throw Error('Wallet session changed')};
  const r=await fetch(origin+(commerce?'/admin/commerce/finance.csv?':'/admin/finance/receipts.csv?')+reportQuery(start,end),{headers:{Authorization:`Bearer ${auth.token}`},cache:'no-store',credentials:'omit',redirect:'error'});check();
  if(r.status===401){session.set(null);throw Error('Session expired')}
  if(!r.ok)throw Error('Export failed: '+r.status);
  const blob=await r.blob();check();const url=URL.createObjectURL(blob);
  try{const a=document.createElement('a');a.href=url;a.download=`canary-${commerce?"commerce":"receipts"}-${start}-${end}.csv`;a.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),1000)}
 }
}
export const finance=new FinanceClient();
