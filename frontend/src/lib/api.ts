import { writable, get } from 'svelte/store';
export const session = writable<{token:string; wallet:string; admin:boolean}|null>(null);
export const origin = import.meta.env.VITE_API_URL || 'http://localhost:8000';
export class ApiError extends Error {
  constructor(public readonly status:number, message:string) { super(message); this.name='ApiError'; }
}
export class ApiClient {
  async request<T=any>(path:string,method='GET',body?:unknown):Promise<T> {
    const auth=get(session);
    const assertCurrent=()=>{if(get(session)?.token!==auth?.token)throw Error('Wallet session changed; retry')};
    const r=await fetch(origin+path,{method,cache:'no-store',credentials:'omit',redirect:'error',headers:{'Content-Type':'application/json',...(auth?{Authorization:`Bearer ${auth.token}`}:{})},...(body===undefined?{}:{body:JSON.stringify(body)})});
    assertCurrent();
    if(r.status===204) return undefined as T;
    const d=await r.json().catch(()=>({detail:'Request failed'}));
    assertCurrent();
    if(!r.ok){
      // Do not clear a newer session due to an old, in-flight request.
      if(r.status===401&&auth)session.set(null);
      throw new ApiError(r.status,typeof d.detail==='string'?d.detail:'Request failed');
    }
    return d;
  }
}
export const api=new ApiClient();
