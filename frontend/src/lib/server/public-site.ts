import {env as priv} from '$env/dynamic/private';
import {env as pub} from '$env/dynamic/public';
export const locales=['en','it'] as const;
export function siteOrigin(){
  const url=new URL(pub.PUBLIC_SITE_URL||'http://localhost:5173');
  if(!['http:','https:'].includes(url.protocol)||url.username||url.password||url.pathname!=='/'||url.search||url.hash)throw Error('Invalid PUBLIC_SITE_URL');
  return url.origin;
}
export function publicUrl(path:string){return siteOrigin()+path;}
export function backendUrl(path:string){return (priv.INTERNAL_API_URL||pub.PUBLIC_API_URL||'http://localhost:8000').replace(/\/$/,'')+path;}
export async function catalog(fetcher:typeof fetch){
  const items:{id:string}[]=[];let after='';
  for(let page=0;page<21;page++){
    const r=await fetcher(backendUrl('/public/catalog?limit=500&after='+encodeURIComponent(after)));
    if(!r.ok)throw Error('Catalog unavailable');
    const data=await r.json();items.push(...data.items);
    if(!data.next)return items;
    if(data.next<=after)throw Error('Invalid catalog cursor');after=data.next;
  }
  throw Error('Catalog limit exceeded');
}
