import {error} from '@sveltejs/kit';
import {backendUrl,publicUrl} from '$lib/server/public-site';
import type {PageServerLoad} from './$types';
export const load:PageServerLoad=async({params,fetch,setHeaders})=>{
  setHeaders({'cache-control':'no-store'});
  const path='/art/'+encodeURIComponent(params.id);
  const r=await fetch(backendUrl('/public'+path));
  if(r.status===404)error(404,'Artwork not found');if(!r.ok)error(503,'Artwork temporarily unavailable');
  return {art:await r.json(),image:path+'/media/full',card:publicUrl(path+'/media/card'),url:publicUrl(path)};
};
